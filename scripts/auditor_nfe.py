"""
AUDITOR FISCAL DE DADOS, ControlFisc
==============================================
Lê XMLs de NF-e em lote e audita a conformidade com a Reforma Tributária
(fase de transição IBS/CBS, NT 2025.002 e Ato Conjunto RFB/CGIBS).

Verificações implementadas (v1):
  R01  Bloco IBSCBS ausente          → risco de REJEIÇÃO a partir de 03/08/2026
  R02  cClassTrib ausente            → risco de rejeição / autuação futura
  R03  NCM genérico ou inválido      → base de crédito comprometida em 2027
  R04  CST ICMS inconsistente c/ CFOP → indício de parametrização errada no ERP
  R05  Valores IBS/CBS divergentes    → cálculo fora da alíquota de teste (0,1% / 0,9%)

Uso:
  python3 auditor_nfe.py <pasta_com_xmls> [saida.html]

Saídas:
  - resumo no terminal
  - auditoria.json (dados estruturados)
  - dashboard HTML executivo (autocontido, abre em qualquer navegador)
"""
import sys
import os
import json
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date

NS = {"nfe": "http://www.portalfiscal.inf.br/nfe"}
PRAZO_REJEICAO = "03/08/2026"

REGRAS = {
    "R01": ("Bloco IBS/CBS ausente", "critico",
            f"Nota será REJEITADA a partir de {PRAZO_REJEICAO} (regime regular)."),
    "R02": ("cClassTrib ausente", "critico",
            "Campo obrigatório da NT 2025.002. Risco de rejeição e autuação."),
    "R03": ("NCM genérico ou inválido", "alto",
            "Compromete enquadramento e crédito de IBS/CBS em 2027."),
    "R04": ("CST ICMS inconsistente com CFOP", "medio",
            "Indício de parametrização incorreta do ERP."),
    "R05": ("Valores IBS/CBS fora da alíquota de teste", "alto",
            "Divergência com 0,1% IBS / 0,9% CBS. Dado sujeito a cruzamento eletrônico."),
}


def t(el, path):
    """Texto de um elemento (ou None)."""
    found = el.find(path, NS)
    return found.text.strip() if found is not None and found.text else None


def auditar_nota(caminho):
    """Audita um XML de NF-e e retorna dict com achados."""
    achados = []
    try:
        root = ET.parse(caminho).getroot()
    except ET.ParseError as e:
        return {"arquivo": os.path.basename(caminho), "erro_leitura": str(e),
                "achados": [("R00", "XML malformado")], "valor": 0.0}

    inf = root.find(".//nfe:infNFe", NS)
    if inf is None:
        return {"arquivo": os.path.basename(caminho), "erro_leitura": "infNFe ausente",
                "achados": [("R00", "Estrutura inválida")], "valor": 0.0}

    nnf = t(inf, "nfe:ide/nfe:nNF") or "?"
    valor = float(t(inf, "nfe:total/nfe:ICMSTot/nfe:vNF") or 0)

    for det in inf.findall("nfe:det", NS):
        ncm = t(det, "nfe:prod/nfe:NCM")
        cfop = t(det, "nfe:prod/nfe:CFOP")
        vprod = float(t(det, "nfe:prod/nfe:vProd") or 0)
        imposto = det.find("nfe:imposto", NS)

        # R01, bloco IBSCBS
        ibscbs = imposto.find("nfe:IBSCBS", NS) if imposto is not None else None
        if ibscbs is None:
            achados.append("R01")
        else:
            # R02, cClassTrib
            if t(ibscbs, "nfe:cClassTrib") is None:
                achados.append("R02")
            # R05, alíquotas de teste
            vibs = t(ibscbs, "nfe:gIBSCBS/nfe:gIBSUF/nfe:vIBSUF")
            vcbs = t(ibscbs, "nfe:gIBSCBS/nfe:gCBS/nfe:vCBS")
            if vibs and abs(float(vibs) - vprod * 0.001) > 0.05:
                achados.append("R05")
            if vcbs and abs(float(vcbs) - vprod * 0.009) > 0.05:
                achados.append("R05")

        # R03, NCM
        if not ncm or len(ncm) != 8 or ncm == "00000000":
            achados.append("R03")

        # R04, CST x CFOP (regra simplificada: CST 40/41 isento com CFOP de venda tributada)
        cst = None
        if imposto is not None:
            for icms_tag in imposto.iter():
                tag = icms_tag.tag.split("}")[-1]
                if tag == "CST":
                    cst = icms_tag.text
                    break
        if cst in ("40", "41") and cfop in ("5102", "6102", "5101", "6101"):
            achados.append("R04")

    return {"arquivo": os.path.basename(caminho), "nNF": nnf,
            "valor": valor, "achados": sorted(set(achados))}


def coletar_emissoes(pasta):
    """Agrega o que foi efetivamente emitido, por código de produto.
    Retorna {cProd: {"ncms": set, "valor": float, "notas": int}}, base do
    cruzamento cadastro × nota (regras C03/C04)."""
    emissoes = {}
    for arq in sorted(os.listdir(pasta)):
        if not arq.lower().endswith(".xml"):
            continue
        try:
            root = ET.parse(os.path.join(pasta, arq)).getroot()
        except ET.ParseError:
            continue
        inf = root.find(".//nfe:infNFe", NS)
        if inf is None:
            continue
        for det in inf.findall("nfe:det", NS):
            cprod = t(det, "nfe:prod/nfe:cProd")
            if not cprod:
                continue
            ncm = t(det, "nfe:prod/nfe:NCM")
            vprod = float(t(det, "nfe:prod/nfe:vProd") or 0)
            reg = emissoes.setdefault(cprod, {"ncms": set(), "valor": 0.0, "notas": 0})
            if ncm:
                reg["ncms"].add(ncm)
            reg["valor"] += vprod
            reg["notas"] += 1
    return emissoes


def consolidar(resultados):
    total = len(resultados)
    com_problema = [r for r in resultados if r["achados"]]
    valor_total = sum(r["valor"] for r in resultados)
    valor_risco = sum(r["valor"] for r in resultados
                      if any(a in ("R01", "R02") for a in r["achados"]))
    valor_com_achado = sum(r["valor"] for r in com_problema)
    contagem = Counter(a for r in resultados for a in r["achados"])
    return {
        "data_auditoria": date.today().isoformat(),
        "total_notas": total,
        "notas_com_problema": len(com_problema),
        "pct_risco": round(100 * len(com_problema) / total, 1) if total else 0,
        "valor_total": round(valor_total, 2),
        "valor_em_risco_rejeicao": round(valor_risco, 2),
        "pct_valor_risco": round(100 * valor_risco / valor_total, 1) if valor_total else 0,
        "valor_notas_com_achado": round(valor_com_achado, 2),
        "pct_valor_com_achado": round(100 * valor_com_achado / valor_total, 1) if valor_total else 0,
        "por_regra": {r: contagem.get(r, 0) for r in REGRAS},
        "detalhe": resultados,
    }


def brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def gerar_dashboard(res, saida):
    total = res["total_notas"]
    sev_cores = {"critico": "#C43B2E", "alto": "#D98A1F", "medio": "#8A8F98"}
    barras = ""
    max_c = max(res["por_regra"].values()) or 1
    for cod, (nome, sev, impacto) in REGRAS.items():
        n = res["por_regra"][cod]
        pct = round(100 * n / total, 1) if total else 0
        w = round(100 * n / max_c, 1)
        barras += f"""
        <div class="regra">
          <div class="regra-head">
            <span class="cod" style="background:{sev_cores[sev]}">{cod}</span>
            <span class="nome">{nome}</span>
            <span class="num">{n} notas <em>({pct}%)</em></span>
          </div>
          <div class="track"><div class="fill" style="width:{w}%;background:{sev_cores[sev]}"></div></div>
          <p class="impacto">{impacto}</p>
        </div>"""

    conforme = total - res["notas_com_problema"]
    pct_ok = round(100 * conforme / total, 1) if total else 0

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Diagnóstico Fiscal de Dados, ControlFisc</title>
<style>
  :root {{
    --tinta: #14181F; --papel: #F7F6F2; --linha: #D8D5CC;
    --critico: #C43B2E; --alerta: #D98A1F; --ok: #2E7D4F; --neutro: #8A8F98;
  }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{
    background: var(--papel); color: var(--tinta);
    font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    line-height: 1.5; padding: 32px 20px 60px;
  }}
  .wrap {{ max-width: 880px; margin: 0 auto; }}
  header {{ border-bottom: 3px solid var(--tinta); padding-bottom: 16px; margin-bottom: 28px; }}
  .eyebrow {{ font-family: ui-monospace, "Cascadia Mono", monospace; font-size: 11px;
    letter-spacing: .18em; text-transform: uppercase; color: var(--neutro); }}
  h1 {{ font-size: clamp(24px, 4.5vw, 34px); font-weight: 800; letter-spacing: -0.02em; margin-top: 6px; }}
  h1 .destaque {{ color: var(--critico); }}
  .meta {{ font-family: ui-monospace, monospace; font-size: 12px; color: var(--neutro); margin-top: 8px; }}

  /* Carimbo de exposição, elemento assinatura */
  .carimbo {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 1px;
    background: var(--linha); border: 1.5px solid var(--tinta); margin: 26px 0;
  }}
  .celula {{ background: #fff; padding: 18px 20px; }}
  .celula .rotulo {{ font-family: ui-monospace, monospace; font-size: 10.5px;
    letter-spacing: .14em; text-transform: uppercase; color: var(--neutro); }}
  .celula .valor {{ font-size: clamp(22px, 5vw, 32px); font-weight: 800;
    letter-spacing: -0.02em; margin-top: 4px; font-variant-numeric: tabular-nums; }}
  .valor.risco {{ color: var(--critico); }}
  .valor.dinheiro {{ color: var(--tinta); }}
  .celula .sub {{ font-size: 12px; color: var(--neutro); margin-top: 2px; }}

  .prazo {{
    background: var(--tinta); color: var(--papel); padding: 14px 18px;
    font-family: ui-monospace, monospace; font-size: 13px; margin-bottom: 32px;
  }}
  .prazo b {{ color: #F2B84B; }}

  h2 {{ font-size: 13px; font-family: ui-monospace, monospace; letter-spacing: .16em;
    text-transform: uppercase; color: var(--neutro); margin: 34px 0 14px;
    border-bottom: 1px solid var(--linha); padding-bottom: 6px; }}

  .regra {{ margin-bottom: 20px; }}
  .regra-head {{ display: flex; align-items: baseline; gap: 10px; flex-wrap: wrap; }}
  .cod {{ font-family: ui-monospace, monospace; font-size: 11px; color: #fff;
    padding: 2px 7px; font-weight: 700; }}
  .nome {{ font-weight: 700; font-size: 15px; }}
  .num {{ margin-left: auto; font-variant-numeric: tabular-nums; font-size: 14px; font-weight: 700; }}
  .num em {{ font-style: normal; color: var(--neutro); font-weight: 400; }}
  .track {{ height: 8px; background: #E9E7E0; margin-top: 8px; }}
  .fill {{ height: 100%; }}
  .impacto {{ font-size: 12.5px; color: var(--neutro); margin-top: 6px; }}

  .conformidade {{ display: flex; height: 30px; border: 1.5px solid var(--tinta); margin: 6px 0 8px;
    font-family: ui-monospace, monospace; font-size: 11.5px; font-weight: 700; }}
  .conformidade .ok {{ background: var(--ok); color: #fff; display:flex; align-items:center;
    padding-left: 10px; overflow: hidden; white-space: nowrap; }}
  .conformidade .nok {{ background: var(--critico); color: #fff; display:flex; align-items:center;
    justify-content: flex-end; padding-right: 10px; flex: 1; overflow: hidden; white-space: nowrap; }}

  footer {{ margin-top: 44px; border-top: 3px solid var(--tinta); padding-top: 14px;
    display: flex; justify-content: space-between; flex-wrap: wrap; gap: 8px;
    font-family: ui-monospace, monospace; font-size: 11px; color: var(--neutro); }}
  @media (prefers-reduced-motion: no-preference) {{
    .fill {{ animation: crescer .9s ease-out both; }}
    @keyframes crescer {{ from {{ width: 0 }} }}
  }}
  /* ---- barra de ações (some na impressão) ---- */
  .barra-acoes {{ position:fixed; top:16px; right:16px; display:flex; gap:8px; z-index:50; }}
  .barra-acoes button {{ background:var(--tinta); color:var(--papel); border:none;
    padding:9px 16px; font-family:ui-monospace,monospace; font-size:11px; font-weight:700;
    letter-spacing:.1em; text-transform:uppercase; cursor:pointer; box-shadow:0 2px 10px rgba(0,0,0,.12); }}
  .barra-acoes button:hover {{ background:#2A3038; }}

  @media print {{
    @page {{ size:A4 portrait; margin:14mm 12mm; }}
    body {{ background:#fff; padding:0; font-size:11pt; }}
    .wrap {{ max-width:none; }}
    .barra-acoes {{ display:none !important; }}
    header {{ border-bottom:2.5px solid #000; }}
    h1 {{ font-size:22pt; }}
    h2 {{ page-break-after:avoid; }}
    table, .carimbo, .metodo, .cartao {{ page-break-inside:avoid; }}
    tr {{ page-break-inside:avoid; }}
    a[href^="http"]::after {{ content:" (" attr(href) ")"; font-size:8pt; color:#666; }}
    footer {{ border-top:1px solid #999; font-size:8.5pt; padding-top:6px;
      margin-top:24px; page-break-inside:avoid; }}
  }}
</style>
</head>
<body>
<div class="barra-acoes">
  <button onclick="window.print()" title="Atalho: P">Exportar PDF</button>
</div>
<div class="wrap">
  <header>
    <div class="eyebrow">Diagnóstico Fiscal de Dados · Reforma Tributária IBS/CBS</div>
    <h1>{res["pct_risco"]}% das notas auditadas<br>apresentam <span class="destaque">risco fiscal</span></h1>
    <div class="meta">BASE AUDITADA: {total} DOCUMENTOS · EMISSÃO JAN–JUN/2026 · GERADO EM {res["data_auditoria"]}</div>
  </header>

  <div class="carimbo">
    <div class="celula">
      <div class="rotulo">Notas em risco de rejeição</div>
      <div class="valor risco">{res["notas_com_problema"]} / {total}</div>
      <div class="sub">regras R01–R05</div>
    </div>
    <div class="celula">
      <div class="rotulo">Faturamento exposto</div>
      <div class="valor dinheiro">{brl(res["valor_em_risco_rejeicao"])}</div>
      <div class="sub">{res["pct_valor_risco"]}% do valor total emitido (R01/R02)</div>
    </div>
  </div>

  <div class="prazo">PRAZO REGULATÓRIO, a partir de <b>{PRAZO_REJEICAO}</b>, documentos sem os campos
  IBS/CBS preenchidos serão rejeitados para empresas do regime regular (Ato CGIBS).</div>

  <h2>Conformidade geral da base</h2>
  <div class="conformidade">
    <div class="ok" style="width:{pct_ok}%">CONFORME {pct_ok}%</div>
    <div class="nok">EM RISCO {res["pct_risco"]}%</div>
  </div>

  <h2>Achados por regra de auditoria</h2>
  {barras}

  <footer>
    <span>CONTROLFISC · INTELIGÊNCIA DE DADOS FISCAIS</span>
    <span>AUDITOR NF-e v1.0 · NT 2025.002</span>
  </footer>
</div>
<script>
document.addEventListener('keydown', e => {{
  if (e.key && e.key.toLowerCase() === 'p' && !e.metaKey && !e.ctrlKey) {{
    e.preventDefault(); window.print();
  }}
}});
</script>
</body>
</html>"""
    with open(saida, "w", encoding="utf-8") as f:
        f.write(html)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    pasta = sys.argv[1]
    saida_html = sys.argv[2] if len(sys.argv) > 2 else "dashboard_diagnostico.html"

    arquivos = [os.path.join(pasta, f) for f in sorted(os.listdir(pasta)) if f.lower().endswith(".xml")]
    if not arquivos:
        print(f"Nenhum XML encontrado em {pasta}")
        sys.exit(1)

    print(f"Auditando {len(arquivos)} documentos fiscais...")
    resultados = [auditar_nota(a) for a in arquivos]
    res = consolidar(resultados)

    with open("auditoria.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    gerar_dashboard(res, saida_html)

    print(f"\n=== RESUMO ===")
    print(f"Notas auditadas:        {res['total_notas']}")
    print(f"Notas com problema:     {res['notas_com_problema']} ({res['pct_risco']}%)")
    print(f"Faturamento exposto:    {brl(res['valor_em_risco_rejeicao'])} ({res['pct_valor_risco']}% do total)")
    print(f"\nPor regra:")
    for cod, (nome, sev, _) in REGRAS.items():
        print(f"  {cod} [{sev:^7}] {nome}: {res['por_regra'][cod]}")
    print(f"\nSaídas: auditoria.json · {saida_html}")


if __name__ == "__main__":
    main()
