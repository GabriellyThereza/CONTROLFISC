"""
SIMULADOR DE SPLIT PAYMENT, Lordam Intelligence (Fase 3)
==========================================================
Projeta o impacto do split payment (2027+) no fluxo de caixa da empresa,
a partir dos documentos fiscais emitidos.

Lógica: no split payment, o tributo é separado no momento do pagamento e
NÃO transita pela conta da empresa. Hoje, esse dinheiro circula no caixa
entre o recebimento e o recolhimento (em média 25–40 dias).

Premissas configuráveis (edite abaixo ou passe por argumento):
  ALIQUOTA_IVA      alíquota de referência do IVA Dual (padrão 26,5%, "por fora")
  DIAS_FLOAT_ATUAL  dias médios que o imposto hoje fica no caixa antes do recolhimento

Uso:
  python3 simulador_split_payment.py <pasta_xmls> [saida.html] [aliquota] [dias_float]
"""
import sys
import os
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import date

NS = {"nfe": "http://www.portalfiscal.inf.br/nfe"}

ALIQUOTA_IVA = 0.265      # referência da alíquota-padrão estimada do IVA Dual
DIAS_FLOAT_ATUAL = 30     # dias médios de permanência do imposto no caixa hoje

MESES_PT = {1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
            7: "Jul", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dez"}


def t(el, path):
    f = el.find(path, NS)
    return f.text.strip() if f is not None and f.text else None


def brl(v):
    return f"R$ {v:,.0f}".replace(",", ".")


def coletar(pasta):
    por_mes = defaultdict(float)
    por_cliente = defaultdict(float)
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
        vnf = float(t(inf, "nfe:total/nfe:ICMSTot/nfe:vNF") or 0)
        dh = t(inf, "nfe:ide/nfe:dhEmi") or "2026-01-01"
        mes = int(dh[5:7])
        cliente = t(inf, "nfe:dest/nfe:xNome") or "NÃO IDENTIFICADO"
        por_mes[mes] += vnf
        por_cliente[cliente] += vnf
    return por_mes, por_cliente


def gerar_dashboard(por_mes, por_cliente, aliquota, dias_float, saida):
    fat_total = sum(por_mes.values())
    imposto_total = fat_total * aliquota
    # capital de giro que deixa de circular: imposto médio mensal × (dias de float / 30)
    meses_ativos = len(por_mes) or 1
    imposto_mensal_medio = imposto_total / meses_ativos
    capital_subtraido = imposto_mensal_medio * (dias_float / 30)

    max_fat = max(por_mes.values()) if por_mes else 1
    linhas_mes = ""
    for m in sorted(por_mes):
        fat = por_mes[m]
        imp = fat * aliquota
        w_fat = round(100 * fat / max_fat, 1)
        w_imp = round(100 * imp / max_fat, 1)
        linhas_mes += f"""
        <div class="mes">
          <div class="mes-label">{MESES_PT[m]}</div>
          <div class="mes-barras">
            <div class="barra recebe" style="width:{w_fat}%"><span>{brl(fat - imp)} entra na conta</span></div>
            <div class="barra retido" style="width:{w_imp}%"><span>{brl(imp)} retido na fonte</span></div>
          </div>
        </div>"""

    top_clientes = sorted(por_cliente.items(), key=lambda x: -x[1])[:5]
    linhas_cli = ""
    for nome, fat in top_clientes:
        imp = fat * aliquota
        linhas_cli += f"""<tr><td>{nome}</td>
          <td class="num">{brl(fat)}</td><td class="num retido-txt">−{brl(imp)}</td>
          <td class="num">{brl(fat - imp)}</td></tr>"""

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Simulador Split Payment 2027, Lordam Intelligence</title>
<style>
  :root {{ --tinta:#14181F; --papel:#F7F6F2; --linha:#D8D5CC;
    --retido:#C43B2E; --recebe:#2E7D4F; --neutro:#8A8F98; --ambar:#F2B84B; }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ background:var(--papel); color:var(--tinta);
    font-family:"Segoe UI",system-ui,-apple-system,sans-serif; line-height:1.5; padding:32px 20px 60px; }}
  .wrap {{ max-width:880px; margin:0 auto; }}
  header {{ border-bottom:3px solid var(--tinta); padding-bottom:16px; margin-bottom:26px; }}
  .eyebrow {{ font-family:ui-monospace,monospace; font-size:11px; letter-spacing:.18em;
    text-transform:uppercase; color:var(--neutro); }}
  h1 {{ font-size:clamp(24px,4.5vw,34px); font-weight:800; letter-spacing:-.02em; margin-top:6px; }}
  h1 .destaque {{ color:var(--retido); }}
  .premissas {{ font-family:ui-monospace,monospace; font-size:12px; color:var(--neutro); margin-top:8px; }}

  .carimbo {{ display:grid; grid-template-columns:1fr 1fr; gap:1px; background:var(--linha);
    border:1.5px solid var(--tinta); margin:24px 0; }}
  .celula {{ background:#fff; padding:18px 20px; }}
  .rotulo {{ font-family:ui-monospace,monospace; font-size:10.5px; letter-spacing:.14em;
    text-transform:uppercase; color:var(--neutro); }}
  .valor {{ font-size:clamp(22px,5vw,32px); font-weight:800; letter-spacing:-.02em;
    margin-top:4px; font-variant-numeric:tabular-nums; }}
  .valor.retido-txt {{ color:var(--retido); }}
  .sub {{ font-size:12px; color:var(--neutro); margin-top:2px; }}

  .alerta {{ background:var(--tinta); color:var(--papel); padding:14px 18px;
    font-family:ui-monospace,monospace; font-size:13px; margin-bottom:30px; }}
  .alerta b {{ color:var(--ambar); }}

  h2 {{ font-size:13px; font-family:ui-monospace,monospace; letter-spacing:.16em;
    text-transform:uppercase; color:var(--neutro); margin:32px 0 14px;
    border-bottom:1px solid var(--linha); padding-bottom:6px; }}

  .mes {{ display:flex; gap:12px; align-items:center; margin-bottom:12px; }}
  .mes-label {{ font-family:ui-monospace,monospace; font-size:12px; font-weight:700; width:34px; }}
  .mes-barras {{ flex:1; }}
  .barra {{ height:22px; margin-bottom:3px; display:flex; align-items:center;
    padding-left:8px; overflow:hidden; white-space:nowrap; min-width:fit-content; }}
  .barra span {{ font-family:ui-monospace,monospace; font-size:10.5px; color:#fff; font-weight:700; }}
  .recebe {{ background:var(--recebe); }}
  .retido {{ background:var(--retido); }}

  table {{ width:100%; border-collapse:collapse; font-size:13.5px; }}
  th {{ text-align:left; font-family:ui-monospace,monospace; font-size:10.5px;
    letter-spacing:.12em; text-transform:uppercase; color:var(--neutro);
    border-bottom:1.5px solid var(--tinta); padding:8px 6px; }}
  td {{ padding:9px 6px; border-bottom:1px solid var(--linha); }}
  .num {{ text-align:right; font-variant-numeric:tabular-nums; font-weight:600; }}
  .retido-txt {{ color:var(--retido); }}
  th.num {{ text-align:right; }}

  .metodo {{ border:1.5px solid var(--tinta); background:#fff; margin-top:8px; }}
  .metodo .cab {{ background:var(--tinta); color:var(--papel); padding:9px 16px;
    font-family:ui-monospace,monospace; font-size:11px; letter-spacing:.14em; text-transform:uppercase; }}
  .metodo .corpo {{ padding:16px 18px; }}
  .formula {{ font-family:ui-monospace,monospace; font-size:13px; background:#F2F1EC;
    border-left:3px solid var(--retido); padding:10px 14px; margin:8px 0 14px; }}
  .passo {{ display:flex; gap:10px; font-size:13.5px; margin-bottom:7px; }}
  .passo b {{ font-family:ui-monospace,monospace; color:var(--retido); flex:0 0 20px; }}
  .limites {{ margin-top:14px; padding-top:12px; border-top:1px solid var(--linha); }}
  .limites li {{ font-size:12.5px; color:var(--neutro); margin-bottom:5px; margin-left:16px; }}
  .limites strong {{ color:var(--tinta); }}
  footer {{ margin-top:44px; border-top:3px solid var(--tinta); padding-top:14px;
    display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px;
    font-family:ui-monospace,monospace; font-size:11px; color:var(--neutro); }}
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
    <div class="eyebrow">Simulador Split Payment · Projeção 2027</div>
    <h1>{brl(capital_subtraido)} deixam de circular<br>no seu <span class="destaque">capital de giro</span></h1>
    <div class="premissas">PREMISSAS: ALÍQUOTA IVA {aliquota*100:.1f}% ("POR FORA") · FLOAT ATUAL {dias_float} DIAS · BASE: EMISSÕES {meses_ativos} MESES · GERADO {date.today().isoformat()}</div>
  </header>

  <div class="carimbo">
    <div class="celula">
      <div class="rotulo">Imposto retido na fonte / mês</div>
      <div class="valor retido-txt">{brl(imposto_mensal_medio)}</div>
      <div class="sub">valor que hoje entra na conta e em 2027 não entra</div>
    </div>
    <div class="celula">
      <div class="rotulo">Capital de giro a repor</div>
      <div class="valor">{brl(capital_subtraido)}</div>
      <div class="sub">necessidade adicional estimada de caixa</div>
    </div>
  </div>

  <div class="alerta">COMO FUNCIONA, no split payment, o tributo é separado <b>no momento do pagamento</b>
  e transferido direto ao fisco. O dinheiro que hoje circula ~{dias_float} dias no seu caixa
  entre o recebimento e o recolhimento <b>simplesmente não entra</b>.</div>

  <h2>Fluxo mensal projetado, o que entra × o que é retido</h2>
  {linhas_mes}

  <h2>Impacto por cliente (top 5)</h2>
  <table>
    <tr><th>Cliente</th><th class="num">Faturamento</th><th class="num">Retido na fonte</th><th class="num">Entra na conta</th></tr>
    {linhas_cli}
  </table>

  <h2>Como este número foi calculado</h2>
  <div class="metodo">
    <div class="cab">Metodologia da projeção</div>
    <div class="corpo">
      <div class="passo"><b>1.</b><div>Somamos o valor total (vNF) de todos os documentos fiscais da base:
        <strong>{brl(fat_total)}</strong> em {meses_ativos} meses de emissão.</div></div>
      <div class="passo"><b>2.</b><div>Aplicamos a alíquota de referência do IVA Dual sobre o faturamento,
        obtendo o tributo que passará a ser retido na fonte.</div></div>
      <div class="passo"><b>3.</b><div>Dividimos pelo número de meses da base para chegar ao valor mensal médio.</div></div>
      <div class="passo"><b>4.</b><div>Multiplicamos pelo período em que o imposto hoje permanece no caixa
        (float) antes do recolhimento, é esse o capital de giro que deixa de circular.</div></div>

      <div class="formula">
        imposto_mensal = ({brl(fat_total)} × {aliquota*100:.1f}%) ÷ {meses_ativos} meses = <strong>{brl(imposto_mensal_medio)}</strong><br>
        capital_a_repor = {brl(imposto_mensal_medio)} × ({dias_float} dias ÷ 30) = <strong>{brl(capital_subtraido)}</strong>
      </div>

      <div class="limites">
        <strong style="font-size:13px">Premissas e limites desta projeção</strong>
        <ul>
          <li><strong>Alíquota de referência ({aliquota*100:.1f}%)</strong> é estimativa da alíquota-padrão do IVA Dual.
            O percentual definitivo depende de regulamentação, ajuste este parâmetro conforme a norma vigente.</li>
          <li><strong>Não considera créditos de IBS/CBS</strong> sobre as compras da empresa. O impacto líquido no caixa
            será menor na medida em que a empresa apure créditos. Esta é uma projeção de <strong>ordem de grandeza</strong>,
            não de apuração fiscal.</li>
          <li><strong>Float de {dias_float} dias</strong> é premissa configurável. Deve ser calibrado com o prazo real entre
            recebimento e recolhimento da empresa.</li>
          <li><strong>Base:</strong> documentos de saída da amostra fornecida. Não inclui operações não documentadas
            por NF-e modelo 55, nem regimes específicos ou diferenciados.</li>
          <li>A obrigatoriedade do split payment ocorre a partir de <strong>2027</strong>, conforme cronograma da transição.</li>
        </ul>
      </div>
    </div>
  </div>

  <footer>
    <span>LORDAM INTELLIGENCE · INTELIGÊNCIA DE DADOS FISCAIS</span>
    <span>SIMULADOR v1.0 · PREMISSAS AJUSTÁVEIS POR CLIENTE</span>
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
    return fat_total, imposto_mensal_medio, capital_subtraido


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    pasta = sys.argv[1]
    saida = sys.argv[2] if len(sys.argv) > 2 else "simulador_split_payment.html"
    aliquota = float(sys.argv[3]) if len(sys.argv) > 3 else ALIQUOTA_IVA
    dias = int(sys.argv[4]) if len(sys.argv) > 4 else DIAS_FLOAT_ATUAL

    por_mes, por_cliente = coletar(pasta)
    fat, imp_mes, capital = gerar_dashboard(por_mes, por_cliente, aliquota, dias, saida)

    print("=== SIMULAÇÃO SPLIT PAYMENT ===")
    print(f"Faturamento na base:       {brl(fat)}")
    print(f"Imposto retido/mês (méd.): {brl(imp_mes)}")
    print(f"Capital de giro a repor:   {brl(capital)}")
    print(f"Dashboard: {saida}")


if __name__ == "__main__":
    main()
