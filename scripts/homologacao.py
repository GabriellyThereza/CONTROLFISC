"""
HOMOLOGAÇÃO · Lordam Intelligence
=================================
Instrumento que dá efeito à ADR-005: nenhuma correção é definitiva sem
validação de profissional tributarista habilitado.

Problema que resolve
--------------------
Um lote pode ter dezenas de milhares de correções. Ninguém homologa linha a
linha. O tributarista decide sobre **classes de correção**, "todo produto
P-1003 passa do NCM 00000000 para 39241000", e a decisão se propaga para
todas as notas da classe.

Fluxo
-----
1. `gerar_pacote()` produz um HTML autocontido, offline, com as classes de
   correção. O consultor envia ao contador por e-mail.
2. O contador abre no navegador, aprova ou rejeita cada classe, assina com
   nome e CRC, e baixa um arquivo `decisao_homologacao.json`.
3. `aplicar_decisao()` recebe o JSON, confere a impressão digital do lote e
   carimba a trilha: APROVADA ou REJEITADA, com responsável e data.

Integridade
-----------
O pacote embute o SHA-256 da trilha. Se a trilha for alterada depois do envio,
a decisão não se aplica, o sistema recusa. O contador assina uma versão
específica, não um documento genérico.
"""
import hashlib
import json
from datetime import datetime
from html import escape

# Classes de correção que NÃO derivam de tabela de-para: a decisão é sobre
# a regra em si, não sobre um valor específico.
CLASSES_POR_REGRA = {
    "R00": ("Documento ilegível",
            "O XML não pôde ser lido. Nenhuma correção automática é possível, "
            "exige reemissão ou reexportação do ERP."),
    "R01": ("Inserir grupo IBS/CBS ausente",
            "Documento emitido sem o grupo de tributação IBS/CBS. O grupo é inserido "
            "com base no valor do produto (vBC = vProd) e nas alíquotas de teste da "
            "fase de transição. Fundamento: NT 2025.002."),
    "R05": ("Recalcular valores de IBS/CBS divergentes",
            "Recálculo determinístico: vIBS = vProd × 0,1% e vCBS = vProd × 0,9% "
            "(alíquotas de teste da transição). Tolerância de R$ 0,05 por item."),
}

# Regras cuja decisão é uma entrada de tabela de-para: cada par
# (valor anterior → valor corrigido) é uma decisão separada.
REGRAS_DE_PARA = {
    "R02": "cClassTrib atribuído por NCM",
    "R03": "NCM corrigido por produto",
    "R04": "CST corrigido por CFOP",
}


def impressao_digital(trilha):
    """SHA-256 do conteúdo material da trilha. Ignora timestamps."""
    base = "|".join(
        f"{t['arquivo']}:{t['regra']}:{t['campo']}:{t['valor_antes']}:{t['valor_depois']}"
        for t in sorted(trilha, key=lambda x: (x["arquivo"], x["regra"], x["campo"]))
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


def agrupar_classes(trilha):
    """Agrupa as correções em classes de decisão.

    Devolve uma lista de dicionários ordenada por exposição financeira
    decrescente, o tributarista revisa primeiro o que mais pesa.
    """
    classes = {}
    for t in trilha:
        regra = t["regra"]
        if regra in REGRAS_DE_PARA:
            chave = (regra, t["valor_antes"], t["valor_depois"])
            titulo = REGRAS_DE_PARA[regra]
            detalhe = f"{t['valor_antes']}  →  {t['valor_depois']}"
        else:
            chave = (regra, "", "")
            titulo, detalhe = CLASSES_POR_REGRA.get(
                regra, (regra, "Sem descrição cadastrada."))

        c = classes.setdefault(chave, {
            "id": "",
            "regra": regra,
            "titulo": titulo,
            "detalhe": detalhe,
            "fundamento": t.get("fundamento", ""),
            "motivo": t.get("motivo", ""),
            "campo": t["campo"],
            "notas": 0,
            "valor": 0.0,
            "exemplos": [],
        })
        c["notas"] += 1
        c["valor"] += float(t.get("valor_nf", 0) or 0)
        if len(c["exemplos"]) < 3:
            c["exemplos"].append(t.get("numero_nf", "") or t["arquivo"])

    lista = sorted(classes.values(), key=lambda c: -c["valor"])
    for i, c in enumerate(lista, 1):
        c["id"] = f"C{i:03d}"
        c["valor"] = round(c["valor"], 2)
    return lista


def _brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")


_CSS = """
:root{--tinta:#14181F;--papel:#F7F6F2;--branco:#fff;--linha:#D8D5CC;--critico:#C43B2E;
--ok:#2E7D4F;--neutro:#8A8F98;--ambar:#F2B84B;--suave:#EFEDE6}
*{margin:0;padding:0;box-sizing:border-box}
body{background:var(--suave);color:var(--tinta);font-family:-apple-system,"Segoe UI",system-ui,sans-serif;
line-height:1.5;-webkit-font-smoothing:antialiased}
.barra{background:var(--tinta);color:var(--papel);padding:0 22px;height:48px;display:flex;
align-items:center;gap:14px;position:sticky;top:0;z-index:20}
.marca{font-weight:800;font-size:15px}.marca span{color:var(--ambar)}
.barra .tag{font-family:ui-monospace,monospace;font-size:10px;letter-spacing:.14em;
text-transform:uppercase;color:#9AA0A8;border:1px solid #363B44;padding:3px 8px}
.wrap{max-width:900px;margin:0 auto;padding:32px 24px 80px}
.eyebrow{font-family:ui-monospace,monospace;font-size:10.5px;letter-spacing:.16em;
text-transform:uppercase;color:var(--neutro)}
h1{font-size:30px;font-weight:800;letter-spacing:-.025em;margin-top:5px}
.chamada{color:var(--neutro);font-size:14.5px;margin-top:8px;max-width:64ch}
h2{font-size:11px;font-family:ui-monospace,monospace;letter-spacing:.16em;text-transform:uppercase;
color:var(--neutro);margin:34px 0 12px;padding-bottom:7px;border-bottom:1px solid var(--linha)}
.aviso{background:var(--tinta);color:var(--papel);padding:15px 18px;font-size:13px;margin:20px 0;line-height:1.55}
.aviso b{color:var(--ambar)}
.selo{border:1.5px solid var(--linha);background:var(--branco);padding:13px 16px;margin:16px 0;
font-family:ui-monospace,monospace;font-size:11px;color:var(--neutro);word-break:break-all}
.selo b{color:var(--tinta);letter-spacing:.06em}
.classe{border:1.5px solid var(--tinta);background:var(--branco);margin-bottom:16px}
.classe.aprovada{border-color:var(--ok)}
.classe.rejeitada{border-color:var(--critico);opacity:.72}
.c-cab{background:var(--tinta);color:var(--papel);padding:10px 17px;display:flex;align-items:center;gap:11px}
.c-cab .cid{font-family:ui-monospace,monospace;font-size:11px;font-weight:700;color:var(--ambar)}
.c-cab .ctit{font-size:13.5px;font-weight:700}
.c-cab .creg{margin-left:auto;font-family:ui-monospace,monospace;font-size:9.5px;
letter-spacing:.1em;border:1px solid #3A404A;color:#9AA0A8;padding:3px 8px}
.c-corpo{padding:17px 19px}
.depara{font-family:ui-monospace,monospace;font-size:15px;font-weight:700;
background:var(--suave);padding:11px 15px;margin-bottom:12px;border-left:3px solid var(--ambar)}
.linha-i{display:flex;gap:26px;margin-bottom:11px;flex-wrap:wrap}
.item .r{font-family:ui-monospace,monospace;font-size:9.5px;letter-spacing:.13em;
text-transform:uppercase;color:var(--neutro)}
.item .v{font-size:19px;font-weight:800;margin-top:2px;font-variant-numeric:tabular-nums}
.fund{font-size:13px;color:#4A4F58;border-top:1px solid var(--linha);padding-top:11px;line-height:1.5}
.fund b{color:var(--tinta)}
.exemplos{font-family:ui-monospace,monospace;font-size:11px;color:var(--neutro);margin-top:7px}
.c-acoes{border-top:1px solid var(--linha);padding:12px 17px;display:flex;gap:9px;
align-items:center;background:#FCFBF9}
button{border:1.5px solid var(--tinta);background:var(--branco);color:var(--tinta);
padding:8px 17px;font-family:ui-monospace,monospace;font-size:11px;font-weight:700;
letter-spacing:.09em;text-transform:uppercase;cursor:pointer}
button:hover{background:var(--suave)}
button.sim.on{background:var(--ok);border-color:var(--ok);color:#fff}
button.nao.on{background:var(--critico);border-color:var(--critico);color:#fff}
.estado{margin-left:auto;font-family:ui-monospace,monospace;font-size:10px;
letter-spacing:.1em;text-transform:uppercase;color:var(--neutro)}
.obs{width:100%;margin-top:10px;padding:9px 12px;border:1.5px solid var(--linha);
font-family:inherit;font-size:13px;display:none}
.obs.on{display:block}
.assinatura{border:1.5px solid var(--tinta);background:var(--branco);padding:22px 24px;margin-top:12px}
.campo{margin-bottom:15px}
.campo label{display:block;font-family:ui-monospace,monospace;font-size:10px;letter-spacing:.14em;
text-transform:uppercase;color:var(--neutro);margin-bottom:6px}
.campo input{width:100%;padding:11px 13px;border:1.5px solid var(--linha);font-family:inherit;font-size:14.5px}
.campo input:focus{outline:none;border-color:var(--tinta)}
.dupla{display:flex;gap:15px}.dupla .campo{flex:1}
.placar{background:var(--suave);padding:13px 16px;margin-bottom:16px;font-size:13.5px}
.placar b{font-variant-numeric:tabular-nums}
#baixar{background:var(--tinta);color:var(--papel);border-color:var(--tinta);padding:13px 26px;font-size:12.5px}
#baixar:hover:not(:disabled){background:#2A3038}
#baixar:disabled{background:#C6C3BB;border-color:#C6C3BB;cursor:not-allowed}
footer{margin-top:42px;border-top:1px solid var(--linha);padding-top:13px;
font-family:ui-monospace,monospace;font-size:10.5px;color:var(--neutro);
display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
@media print{.c-acoes,.assinatura,#baixar{display:none}body{background:#fff}}
"""


def gerar_pacote(trilha, saida, cliente=None, analise=None):
    """Gera o HTML autocontido de homologação. Funciona offline, sem servidor."""
    cliente = cliente or "Base auditada"
    analise = analise or datetime.now().strftime("%Y%m%d-%H%M%S")
    classes = agrupar_classes(trilha)
    digital = impressao_digital(trilha)

    total_notas = len({t["arquivo"] for t in trilha})
    total_valor = sum(float(t.get("valor_nf", 0) or 0) for t in trilha)

    blocos = []
    for c in classes:
        depara = (f'<div class="depara">{escape(c["detalhe"])}</div>'
                  if c["regra"] in REGRAS_DE_PARA else "")
        corrigivel = c["regra"] != "R00"
        acoes = (
            f'<button class="sim" onclick="decidir(\'{c["id"]}\',\'APROVADA\')">Aprovar</button>'
            f'<button class="nao" onclick="decidir(\'{c["id"]}\',\'REJEITADA\')">Rejeitar</button>'
            if corrigivel else
            '<span class="estado">Não corrigível, exige reemissão</span>'
        )
        estado = '<span class="estado" id="e_%s">Pendente</span>' % c["id"] if corrigivel else ""
        blocos.append(f"""
<div class="classe" id="cl_{c['id']}" data-corrigivel="{'1' if corrigivel else '0'}">
  <div class="c-cab">
    <span class="cid">{c['id']}</span>
    <span class="ctit">{escape(c['titulo'])}</span>
    <span class="creg">{c['regra']} · {escape(c['campo'])}</span>
  </div>
  <div class="c-corpo">
    {depara}
    <div class="linha-i">
      <div class="item"><div class="r">Notas afetadas</div><div class="v">{c['notas']}</div></div>
      <div class="item"><div class="r">Valor das notas</div><div class="v">{_brl(c['valor'])}</div></div>
    </div>
    <div class="fund"><b>Fundamento:</b> {escape(c['fundamento'])}</div>
    <div class="exemplos">Exemplos: NF {', '.join(escape(str(e)) for e in c['exemplos'])}</div>
  </div>
  <div class="c-acoes">{acoes}{estado}</div>
  <textarea class="obs" id="o_{c['id']}" rows="2"
    placeholder="Motivo da rejeição (obrigatório)"></textarea>
</div>""")

    corrigiveis = sum(1 for c in classes if c["regra"] != "R00")

    html = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Homologação · {escape(cliente)}</title>
<style>{_CSS}</style></head>
<body>
<div class="barra">
  <div class="marca">LORDAM<span>.</span></div>
  <div class="tag">Pacote de Homologação</div>
</div>
<div class="wrap">
  <div class="eyebrow">{escape(cliente)} · Análise {escape(analise)}</div>
  <h1>Homologação das correções</h1>
  <p class="chamada">As {len(trilha)} correções propostas foram agrupadas em
    <b>{len(classes)} classes de decisão</b>. Aprove ou rejeite cada classe. A decisão
    se aplica a todas as notas daquela classe.</p>

  <div class="aviso">
    Nenhuma correção é aplicada por este documento. Ele registra a <b>decisão técnica</b>
    do profissional habilitado. Documentos fiscais já autorizados <b>não são alterados
    nem retransmitidos</b>, a base saneada é evidência técnica e insumo de
    reparametrização do cadastro, não substituição dos documentos transmitidos.
  </div>

  <div class="selo">
    <b>IMPRESSÃO DIGITAL DO LOTE (SHA-256)</b><br>{digital}<br>
    {total_notas} documentos · {_brl(total_valor)} · {len(trilha)} correções propostas<br>
    Alterar a trilha após esta assinatura invalida a decisão.
  </div>

  <h2>Classes de correção · ordenadas por exposição financeira</h2>
  {''.join(blocos)}

  <h2>Assinatura do responsável técnico</h2>
  <div class="assinatura">
    <div class="placar" id="placar">Nenhuma classe decidida ainda.</div>
    <div class="dupla">
      <div class="campo"><label for="nome">Nome completo</label>
        <input type="text" id="nome" autocomplete="off"></div>
      <div class="campo"><label for="crc">Registro CRC / OAB</label>
        <input type="text" id="crc" autocomplete="off"></div>
    </div>
    <div class="campo"><label for="email">E-mail profissional</label>
      <input type="email" id="email" autocomplete="off"></div>
    <button id="baixar" onclick="baixar()" disabled>Baixar decisão assinada</button>
  </div>

  <footer><span>LORDAM INTELLIGENCE</span><span>ADR-005 · HOMOLOGAÇÃO HUMANA OBRIGATÓRIA</span></footer>
</div>

<script>
const DIGITAL = "{digital}";
const ANALISE = "{escape(analise)}";
const CLIENTE = "{escape(cliente)}";
const TOTAL = {corrigiveis};
const decisoes = {{}};

function decidir(id, valor) {{
  decisoes[id] = valor;
  const cl = document.getElementById('cl_' + id);
  cl.className = 'classe ' + (valor === 'APROVADA' ? 'aprovada' : 'rejeitada');
  cl.querySelector('.sim').classList.toggle('on', valor === 'APROVADA');
  cl.querySelector('.nao').classList.toggle('on', valor === 'REJEITADA');
  document.getElementById('e_' + id).textContent = valor;
  document.getElementById('o_' + id).classList.toggle('on', valor === 'REJEITADA');
  atualizar();
}}

function atualizar() {{
  const n = Object.keys(decisoes).length;
  const ap = Object.values(decisoes).filter(v => v === 'APROVADA').length;
  const rj = n - ap;
  document.getElementById('placar').innerHTML =
    '<b>' + n + '</b> de <b>' + TOTAL + '</b> classes decididas · ' +
    '<b>' + ap + '</b> aprovadas · <b>' + rj + '</b> rejeitadas';
  const rejSemMotivo = Object.entries(decisoes)
    .filter(([id, v]) => v === 'REJEITADA' && !document.getElementById('o_' + id).value.trim());
  document.getElementById('baixar').disabled = (n < TOTAL) || rejSemMotivo.length > 0;
}}

document.addEventListener('input', e => {{ if (e.target.classList.contains('obs')) atualizar(); }});

function baixar() {{
  const nome = document.getElementById('nome').value.trim();
  const crc = document.getElementById('crc').value.trim();
  const email = document.getElementById('email').value.trim();
  if (!nome || !crc) {{ alert('Preencha nome e registro profissional.'); return; }}

  const itens = Object.entries(decisoes).map(([id, v]) => ({{
    classe: id, decisao: v,
    observacao: document.getElementById('o_' + id).value.trim()
  }}));

  const doc = {{
    versao: 1,
    analise: ANALISE,
    cliente: CLIENTE,
    impressao_digital: DIGITAL,
    homologado_por: nome,
    registro_profissional: crc,
    email: email,
    data_decisao: new Date().toISOString(),
    decisoes: itens
  }};

  const blob = new Blob([JSON.stringify(doc, null, 2)], {{ type: 'application/json' }});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'decisao_homologacao_' + ANALISE + '.json';
  a.click();
}}
atualizar();
</script>
</body></html>"""

    with open(saida, "w", encoding="utf-8") as f:
        f.write(html)
    return saida, classes, digital


def aplicar_decisao(trilha, caminho_decisao):
    """Carimba a trilha com a decisão do tributarista.

    Levanta ValueError se a impressão digital não bater, sinal de que a trilha
    mudou depois da assinatura.
    """
    with open(caminho_decisao, encoding="utf-8") as f:
        doc = json.load(f)

    esperado = impressao_digital(trilha)
    if doc.get("impressao_digital") != esperado:
        raise ValueError(
            "A decisão não corresponde a esta trilha. A trilha foi alterada após a "
            f"assinatura.\n  esperado: {esperado}\n  recebido: {doc.get('impressao_digital')}"
        )

    classes = agrupar_classes(trilha)
    # mapeia cada correção para o id da sua classe
    de_classe = {}
    for c in classes:
        for t in trilha:
            if t["regra"] in REGRAS_DE_PARA:
                chave = (t["regra"], t["valor_antes"], t["valor_depois"])
                alvo = (c["regra"], *c["detalhe"].split("  →  ")) if c["regra"] in REGRAS_DE_PARA else None
            else:
                chave = (t["regra"], "", "")
                alvo = (c["regra"], "", "")
            if alvo == chave:
                de_classe[id(t)] = c["id"]

    decisao_por_classe = {d["classe"]: d for d in doc["decisoes"]}
    aplicadas = 0
    for t in trilha:
        cid = de_classe.get(id(t))
        d = decisao_por_classe.get(cid)
        if not d:
            continue
        t["status"] = d["decisao"]
        t["homologado_por"] = f"{doc['homologado_por']} ({doc['registro_profissional']})"
        t["data_homologacao"] = doc["data_decisao"]
        if d["decisao"] == "REJEITADA" and d.get("observacao"):
            t["motivo_rejeicao"] = d["observacao"]
        aplicadas += 1

    return {
        "aplicadas": aplicadas,
        "homologado_por": doc["homologado_por"],
        "registro": doc["registro_profissional"],
        "data": doc["data_decisao"],
        "aprovadas": sum(1 for t in trilha if t["status"] == "APROVADA"),
        "rejeitadas": sum(1 for t in trilha if t["status"] == "REJEITADA"),
        "pendentes": sum(1 for t in trilha if t["status"] == "PENDENTE_HOMOLOGACAO"),
    }
