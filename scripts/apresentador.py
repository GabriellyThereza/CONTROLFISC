"""
APRESENTADOR · ControlFisc (v2)
========================================
Apresentação executiva HTML autocontida, com os números reais da análise.
Escrita para o público que decide: CFO, controller, diretoria.

Estrutura narrativa (10 slides):
  1. Capa
  2. O prazo regulatório
  3. Diagnóstico: documentos emitidos
  4. Diagnóstico: cadastro do ERP (onde o erro nasce)
  5. Se nada for feito: a exposição
  6. Quando corrigido: o que muda
  7. Split payment: o caixa de 2027
  8. A decisão: investimento × exposição
  9. Limites do modelo (transparência)
 10. Próximos passos

Zero dependências (stdlib). Navegação: setas ←/→. Tecla P exporta em PDF.
"""
from html import escape as _escape
from datetime import date

PRAZO_REJEICAO = "03/08/2026"

REGRAS_NOME = {
    "R00": "XML malformado",
    "R01": "Bloco IBS/CBS ausente",
    "R02": "cClassTrib ausente",
    "R03": "NCM genérico ou inválido",
    "R04": "CST inconsistente com CFOP",
    "R05": "Valores IBS/CBS divergentes",
}
REGRAS_SEV = {"R00": "critico", "R01": "critico", "R02": "critico",
              "R03": "alto", "R04": "medio", "R05": "alto"}

CAD_NOME = {
    "C01": "NCM inválido no cadastro",
    "C02": "cClassTrib ausente no cadastro",
    "C03": "NCM emitido ≠ NCM cadastrado",
    "C04": "Item emitido fora do cadastro",
    "C05": "CST × CFOP incompatível",
    "C06": "Item ativo sem emissão",
}
CAD_SEV = {"C01": "critico", "C02": "critico", "C03": "alto",
           "C04": "alto", "C05": "medio", "C06": "medio"}


def brl(v, casas=0):
    if casas == 0:
        return f"R$ {v:,.0f}".replace(",", ".")
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _slide(num, total, conteudo, escuro=False):
    cls = "slide escuro" if escuro else "slide"
    return f"""<section class="{cls}">
      {conteudo}
      <div class="rodape"><span>CONTROLFISC</span><span>{num:02d} / {total:02d}</span></div>
    </section>"""


def _barras(por_regra, total_ref, nomes, sevs):
    itens = {k: v for k, v in por_regra.items() if v > 0}
    if not itens:
        return '<p class="texto">Nenhum achado nesta categoria.</p>'
    mx = max(itens.values())
    out = ""
    for cod, n in sorted(itens.items(), key=lambda x: -x[1]):
        sev = sevs.get(cod, "medio")
        w = round(100 * n / mx, 1)
        pct = round(100 * n / total_ref, 1) if total_ref else 0
        out += f"""<div class="regra">
          <div class="rh"><span class="cod {sev}">{cod}</span>
            <span class="rn">{nomes.get(cod, cod)}</span>
            <span class="rv">{n} <em>({pct}%)</em></span></div>
          <div class="trilho"><div class="preenche {sev}" style="width:{w}%"></div></div>
        </div>"""
    return out


def gerar_apresentacao(res_pre, res_pos, trilha, dados_sim, saida,
                       cliente=None, res_cadastro=None, imp=None):
    """
    res_pre / res_pos : auditor_nfe.consolidar()
    trilha            : lista de correções do saneador
    dados_sim         : {imposto_mensal, capital, aliquota, dias_float}
    res_cadastro      : cadastro.auditar_cadastro() (opcional)
    imp               : impacto.calcular() (opcional; se ausente, slides 5/8 são omitidos)
    """
    from impacto import consequencias, beneficios, limites

    nome_cliente = _escape(cliente or "Base auditada")
    total = res_pre["total_notas"]
    pct_risco = res_pre["pct_risco"]
    n_risco = res_pre["notas_com_problema"]
    valor_risco = res_pre["valor_em_risco_rejeicao"]
    pct_valor = res_pre["pct_valor_risco"]
    n_corr = len(trilha)
    pct_pos_ok = round(100 - res_pos["pct_risco"], 1)
    pct_pre_ok = round(100 - pct_risco, 1)

    S = []
    n = 0

    def add(conteudo, escuro=False):
        nonlocal n
        n += 1
        S.append(_slide(n, 0, conteudo, escuro))  # total ajustado ao final

    # 1, CAPA
    add(f"""
      <div class="eyebrow">Diagnóstico Fiscal de Dados · Reforma Tributária IBS/CBS</div>
      <h1>Inteligência de Dados<br>para a Transição Tributária</h1>
      <p class="sub">{nome_cliente} · {total} documentos fiscais auditados
        {f"· {res_cadastro['total_itens']} itens de cadastro" if res_cadastro else ""}</p>
      <div class="risca"></div>
      <p class="meta">Apresentação executiva · {date.today().strftime('%d/%m/%Y')}</p>
    """, escuro=True)

    # 2, O PRAZO
    dias = imp["dias_ate_corte"] if imp else None
    contagem = (f'<div class="contagem"><span class="num">{dias}</span>'
                f'<span class="lbl">dias até a data de corte</span></div>') if dias and dias > 0 else ""
    add(f"""
      <h2>O relógio regulatório já está correndo</h2>
      {contagem}
      <div class="carimbo dois">
        <div class="celula"><div class="rotulo">Rejeição de notas fiscais</div>
          <div class="valor critico-txt">{PRAZO_REJEICAO}</div>
          <div class="sub-c">documentos sem os campos IBS/CBS deixam de ser aceitos</div></div>
        <div class="celula"><div class="rotulo">Cruzamentos eletrônicos</div>
          <div class="valor">2027</div>
          <div class="sub-c">o que foi transmitido errado em 2026 fica armazenado e auditável</div></div>
      </div>
      <div class="faixa"><b>Nota rejeitada = faturamento travado.</b>
        O erro de parametrização de hoje é a autuação de amanhã.</div>
    """)

    # 3, DIAGNÓSTICO: DOCUMENTOS
    add(f"""
      <div class="eyebrow">Fase 1 · Diagnóstico: documentos emitidos</div>
      <h2>Auditamos <u>100%</u> dos documentos, não uma amostra</h2>
      <div class="carimbo dois">
        <div class="celula"><div class="rotulo">Notas em risco</div>
          <div class="valor critico-txt">{pct_risco}%</div>
          <div class="sub-c">{n_risco} de {total} documentos</div></div>
        <div class="celula"><div class="rotulo">Faturamento exposto</div>
          <div class="valor critico-txt">{brl(valor_risco)}</div>
          <div class="sub-c">{pct_valor}% do valor total emitido</div></div>
      </div>
      <div class="achados">{_barras(res_pre["por_regra"], total, REGRAS_NOME, REGRAS_SEV)}</div>
    """)

    # 4, DIAGNÓSTICO: CADASTRO
    if res_cadastro:
        add(f"""
          <div class="eyebrow">Fase 1 · Diagnóstico: cadastro do ERP</div>
          <h2>O erro não nasce na nota. Nasce no cadastro.</h2>
          <p class="texto">Corrigir apenas o documento já emitido não resolve: a próxima nota sai errada de novo.
          Por isso cruzamos o cadastro do ERP com tudo o que foi efetivamente transmitido.</p>
          <div class="carimbo dois">
            <div class="celula"><div class="rotulo">Itens de cadastro com achado</div>
              <div class="valor critico-txt">{res_cadastro['pct_itens_risco']}%</div>
              <div class="sub-c">{res_cadastro['itens_com_achado']} de {res_cadastro['total_itens']} itens</div></div>
            <div class="celula"><div class="rotulo">Faturamento vinculado</div>
              <div class="valor critico-txt">{brl(res_cadastro['valor_exposto'])}</div>
              <div class="sub-c">emitido sob itens com cadastro inconsistente</div></div>
          </div>
          <div class="achados">{_barras(res_cadastro["por_regra"], res_cadastro["total_itens"], CAD_NOME, CAD_SEV)}</div>
        """)
    else:
        add(f"""
          <div class="eyebrow">Fase 1 · Diagnóstico: cadastro do ERP</div>
          <h2>O erro não nasce na nota. Nasce no cadastro.</h2>
          <p class="texto">Corrigir apenas o documento emitido não resolve: a próxima nota sai errada de novo.
          A extração do cadastro do ERP não foi fornecida nesta análise.</p>
          <div class="faixa"><b>Próximo passo recomendado:</b> disponibilizar a extração do cadastro de
          produtos e serviços (cProd, NCM, CST, cClassTrib, CFOP) para o cruzamento cadastro × nota emitida.</div>
        """)

    # 5, SE NADA FOR FEITO
    if imp:
        cons = ""
        for titulo, valor, expl in consequencias(imp):
            cons += f"""<div class="linha-cons">
              <div class="lc-tit">{titulo}</div>
              <div class="lc-val">{valor}</div>
              <div class="lc-exp">{expl}</div>
            </div>"""
        add(f"""
          <div class="eyebrow">Decisão · Cenário A</div>
          <h2>Se nada for feito</h2>
          <div class="cons">{cons}</div>
          <p class="nota-rodape">Estimativas de ordem de grandeza, derivadas das premissas declaradas no slide 09.</p>
        """)

    # 6, QUANDO CORRIGIDO
    ben = ""
    for titulo, desc in beneficios(imp) if imp else []:
        ben += f'<div class="ben"><span class="ck">✓</span><div><b>{titulo}</b><span>{desc}</span></div></div>'
    if not ben:
        ben = '<p class="texto">Benefícios detalhados no relatório técnico.</p>'
    add(f"""
      <div class="eyebrow">Decisão · Cenário B</div>
      <h2>Quando corrigido</h2>
      <div class="carimbo dois compacto">
        <div class="celula"><div class="rotulo">Conformidade da base</div>
          <div class="valor ok-txt">{pct_pre_ok}% → {pct_pos_ok}%</div>
          <div class="sub-c">critério contratual de aceite: ≥ 98%</div></div>
        <div class="celula"><div class="rotulo">Correções rastreadas</div>
          <div class="valor">{n_corr}</div>
          <div class="sub-c">cada uma com motivo, fundamento e homologação</div></div>
      </div>
      <div class="beneficios">{ben}</div>
    """)

    # 7, SPLIT PAYMENT
    imp_mes = dados_sim["imposto_mensal"]
    capital = dados_sim["capital"]
    aliq = dados_sim["aliquota"] * 100
    dias_f = dados_sim["dias_float"]
    add(f"""
      <div class="eyebrow">Fase 3 · Projeção 2027</div>
      <h2>O imposto some do seu fluxo de caixa</h2>
      <p class="texto">Com o split payment, o tributo é separado no momento do pagamento e transferido
      direto ao fisco. O dinheiro que hoje circula ~{dias_f} dias no caixa simplesmente não entra.</p>
      <div class="carimbo dois">
        <div class="celula"><div class="rotulo">Retido na fonte / mês</div>
          <div class="valor critico-txt">{brl(imp_mes)}</div>
          <div class="sub-c">deixa de entrar na conta</div></div>
        <div class="celula"><div class="rotulo">Capital de giro a repor</div>
          <div class="valor">{brl(capital)}</div>
          <div class="sub-c">premissas: IVA {aliq:.1f}% · float {dias_f} dias</div></div>
      </div>
      <div class="faixa"><b>Não considera créditos de IBS/CBS</b> sobre as compras, projeção de ordem de grandeza.</div>
    """)

    # 8, A DECISÃO
    if imp:
        add(f"""
          <div class="eyebrow">Decisão · Retorno</div>
          <h2>Investimento × exposição</h2>
          <div class="balanca">
            <div class="prato">
              <div class="rotulo">Investimento no projeto</div>
              <div class="valor">{brl(imp['investimento'])}</div>
              <div class="sub-c">Fases 1 e 2 · escopo fechado</div>
            </div>
            <div class="versus">×</div>
            <div class="prato risco">
              <div class="rotulo">Exposição estimada</div>
              <div class="valor critico-txt">{brl(imp['exposicao_total'])}</div>
              <div class="sub-c">faturamento travado + glosa estimada</div>
            </div>
          </div>
          <div class="carimbo dois compacto">
            <div class="celula"><div class="rotulo">Relação exposição / investimento</div>
              <div class="valor">{imp['retorno_x']}×</div>
              <div class="sub-c">a exposição supera o investimento nesta proporção</div></div>
            <div class="celula"><div class="rotulo">O projeto equivale a</div>
              <div class="valor">{imp['dias_faturamento_equivalente']} dias</div>
              <div class="sub-c">de faturamento da empresa</div></div>
          </div>
        """)

    # 9, LIMITES
    if imp:
        lim = "".join(f"<li>{l}</li>" for l in limites())
        prem = imp["premissas"]
        add(f"""
          <div class="eyebrow">Transparência</div>
          <h2>Premissas e limites deste estudo</h2>
          <div class="prem">
            <span><b>Alíquota IVA de referência:</b> {prem['aliquota_iva']*100:.1f}%</span>
            <span><b>Dias de emissão travada (cenário):</b> {prem['dias_travados_cenario']}</span>
            <span><b>Glosa aplicada sobre a base:</b> {prem['pct_glosa_credito']*100:.0f}%</span>
            <span><b>Período auditado:</b> {prem['dias_periodo']} dias</span>
          </div>
          <ul class="limites">{lim}</ul>
        """)

    # 10, PRÓXIMOS PASSOS
    add(f"""
      <h1 class="fim">Você já sabe o tamanho<br>da sua exposição.</h1>
      <p class="destaque-ambar">Ainda dá tempo de corrigir.</p>
      <div class="risca"></div>
      <div class="proximos">
        <div><span class="np">01</span> Homologação das correções pelo tributarista responsável</div>
        <div><span class="np">02</span> Reparametrização do cadastro do ERP, correção na origem, não na nota</div>
        <div><span class="np">03</span> Testes de emissão nos ambientes autorizadores</div>
        <div><span class="np">04</span> Monitoramento contínuo até a transição completa</div>
      </div>
      <p class="assinatura">CONTROLFISC · Business Intelligence · Engenharia de Dados · IA</p>
    """, escuro=True)

    T = len(S)
    slides = "\n".join(S).replace("/ 00<", f"/ {T:02d}<")

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Apresentação Executiva · {nome_cliente}</title>
<style>
  :root {{ --tinta:#14181F; --papel:#F7F6F2; --linha:#D8D5CC;
    --critico:#C43B2E; --alto:#D98A1F; --medio:#8A8F98; --ok:#2E7D4F;
    --neutro:#8A8F98; --ambar:#F2B84B; }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ background:#22262E; font-family:"Segoe UI",system-ui,sans-serif; color:var(--tinta);
    display:flex; align-items:center; justify-content:center; min-height:100vh; padding:20px; }}
  .palco {{ width:min(1040px,100%); }}
  .slide {{ display:none; background:var(--papel); aspect-ratio:16/9; min-height:560px;
    padding:40px 50px 30px; position:relative; flex-direction:column; overflow:hidden; }}
  .slide.ativo {{ display:flex; }}
  .slide.escuro {{ background:var(--tinta); color:var(--papel); justify-content:center; }}

  .eyebrow {{ font-family:ui-monospace,monospace; font-size:11px; letter-spacing:.18em;
    text-transform:uppercase; color:var(--neutro); margin-bottom:5px; }}
  .escuro .eyebrow {{ color:var(--ambar); font-weight:700; }}
  h1 {{ font-size:clamp(28px,3.6vw,42px); font-weight:800; letter-spacing:-.02em; line-height:1.15;
    font-family:Cambria,Georgia,serif; }}
  h2 {{ font-size:clamp(21px,2.7vw,30px); font-weight:800; letter-spacing:-.02em; margin-bottom:12px;
    font-family:Cambria,Georgia,serif; }}
  h2 u {{ text-decoration-color:var(--critico); text-underline-offset:4px; }}
  .sub {{ font-size:16px; color:#C9CCD3; margin-top:14px; }}
  .risca {{ width:110px; height:3px; background:var(--ambar); margin:20px 0 12px; }}
  .meta {{ font-family:ui-monospace,monospace; font-size:11px; color:var(--neutro); }}
  .texto {{ font-size:14.5px; margin-bottom:12px; max-width:92%; }}
  .nota-rodape {{ margin-top:auto; font-size:11.5px; color:var(--neutro); font-style:italic; }}

  .contagem {{ display:flex; align-items:baseline; gap:10px; margin-bottom:12px; }}
  .contagem .num {{ font-size:44px; font-weight:800; color:var(--critico);
    font-family:Cambria,Georgia,serif; font-variant-numeric:tabular-nums; }}
  .contagem .lbl {{ font-family:ui-monospace,monospace; font-size:12px; letter-spacing:.1em;
    text-transform:uppercase; color:var(--neutro); }}

  .carimbo {{ display:grid; gap:1px; background:var(--linha); border:1.5px solid var(--tinta); margin:6px 0 14px; }}
  .carimbo.dois {{ grid-template-columns:1fr 1fr; }}
  .carimbo.compacto .celula {{ padding:12px 16px; }}
  .celula {{ background:#fff; padding:14px 17px; }}
  .rotulo {{ font-family:ui-monospace,monospace; font-size:10px; letter-spacing:.14em;
    text-transform:uppercase; color:var(--neutro); }}
  .valor {{ font-size:clamp(22px,3.2vw,32px); font-weight:800; letter-spacing:-.02em; margin-top:2px;
    font-variant-numeric:tabular-nums; font-family:Cambria,Georgia,serif; }}
  .critico-txt {{ color:var(--critico); }} .ok-txt {{ color:var(--ok); }}
  .sub-c {{ font-size:11.5px; color:var(--neutro); margin-top:2px; }}

  .faixa {{ background:var(--tinta); color:var(--papel); padding:12px 17px; font-size:14px; margin-top:auto; }}
  .faixa b {{ color:var(--ambar); }}

  .achados {{ flex:1; overflow:hidden; }}
  .regra {{ margin-bottom:9px; }}
  .rh {{ display:flex; align-items:baseline; gap:9px; }}
  .cod {{ font-family:ui-monospace,monospace; font-size:10px; color:#fff; padding:2px 6px; font-weight:700; }}
  .cod.critico {{ background:var(--critico); }} .cod.alto {{ background:var(--alto); }}
  .cod.medio {{ background:var(--medio); }}
  .rn {{ font-weight:700; font-size:13px; }}
  .rv {{ margin-left:auto; font-weight:700; font-size:12.5px; font-variant-numeric:tabular-nums; }}
  .rv em {{ font-style:normal; color:var(--neutro); font-weight:400; }}
  .trilho {{ height:6px; background:#E9E7E0; margin-top:4px; }}
  .preenche {{ height:100%; }}
  .preenche.critico {{ background:var(--critico); }} .preenche.alto {{ background:var(--alto); }}
  .preenche.medio {{ background:var(--medio); }}

  .cons {{ border-top:1.5px solid var(--tinta); }}
  .linha-cons {{ display:grid; grid-template-columns:1.1fr 1fr 2.4fr; gap:14px; align-items:baseline;
    padding:13px 0; border-bottom:1px solid var(--linha); }}
  .lc-tit {{ font-weight:700; font-size:14.5px; }}
  .lc-val {{ font-family:Cambria,Georgia,serif; font-weight:800; font-size:21px; color:var(--critico);
    font-variant-numeric:tabular-nums; }}
  .lc-exp {{ font-size:12px; color:var(--neutro); line-height:1.45; }}

  .beneficios {{ display:grid; grid-template-columns:1fr 1fr; gap:10px 22px; margin-top:4px; }}
  .ben {{ display:flex; gap:9px; align-items:flex-start; }}
  .ck {{ color:var(--ok); font-weight:800; font-size:15px; line-height:1.3; }}
  .ben b {{ display:block; font-size:13.5px; }}
  .ben span {{ font-size:11.5px; color:var(--neutro); line-height:1.4; }}

  .balanca {{ display:grid; grid-template-columns:1fr auto 1fr; align-items:center; gap:16px; margin:10px 0 16px; }}
  .prato {{ border:1.5px solid var(--tinta); background:#fff; padding:16px 18px; }}
  .prato.risco {{ border-color:var(--critico); border-width:2px; }}
  .prato .valor {{ font-size:30px; }}
  .versus {{ font-family:Cambria,Georgia,serif; font-size:26px; color:var(--neutro); }}

  .prem {{ display:grid; grid-template-columns:1fr 1fr; gap:6px 22px; margin:6px 0 14px;
    font-size:13px; border-left:3px solid var(--ambar); padding-left:14px; }}
  ul.limites {{ margin-left:18px; }}
  ul.limites li {{ font-size:12.5px; color:var(--neutro); margin-bottom:6px; line-height:1.45; }}

  .destaque-ambar {{ font-size:22px; color:var(--ambar); font-style:italic; margin-top:10px;
    font-family:Cambria,Georgia,serif; }}
  .proximos div {{ font-size:14px; color:#C9CCD3; margin-bottom:7px; display:flex; gap:12px; }}
  .np {{ font-family:ui-monospace,monospace; color:var(--ambar); font-weight:700; }}
  .assinatura {{ margin-top:18px; font-family:ui-monospace,monospace; font-size:11px; color:var(--neutro); }}
  h1.fim {{ color:var(--papel); }}

  .rodape {{ position:absolute; left:50px; right:50px; bottom:14px; display:flex;
    justify-content:space-between; font-family:ui-monospace,monospace; font-size:10px; color:var(--neutro); }}

  .controles {{ display:flex; align-items:center; justify-content:center; gap:14px; margin-top:16px; }}
  .controles button {{ background:var(--papel); color:var(--tinta); border:none; padding:9px 18px;
    font-family:ui-monospace,monospace; font-size:12px; font-weight:700; cursor:pointer; letter-spacing:.06em; }}
  .controles button:hover {{ background:var(--ambar); }}
  .contador {{ color:#9AA0A8; font-family:ui-monospace,monospace; font-size:12px; }}
  .dica {{ text-align:center; color:#6C7280; font-family:ui-monospace,monospace; font-size:10.5px; margin-top:8px; }}

  @media print {{
    body {{ background:#fff; padding:0; }} .controles,.dica {{ display:none; }}
    .slide {{ display:flex !important; page-break-after:always; }}
  }}
</style>
</head>
<body>
<div class="palco">
  {slides}
  <div class="controles">
    <button onclick="mover(-1)">◀ Anterior</button>
    <span class="contador"><span id="atual">1</span> / {T}</span>
    <button onclick="mover(1)">Próximo ▶</button>
    <button onclick="window.print()">Exportar PDF</button>
  </div>
  <p class="dica">Use as setas ← → do teclado para navegar</p>
</div>
<script>
  const slides = document.querySelectorAll('.slide');
  let i = 0;
  function render() {{
    slides.forEach((s, k) => s.classList.toggle('ativo', k === i));
    document.getElementById('atual').textContent = i + 1;
  }}
  function mover(d) {{ i = Math.max(0, Math.min(slides.length - 1, i + d)); render(); }}
  document.addEventListener('keydown', e => {{
    if (e.key === 'ArrowRight' || e.key === ' ') {{ e.preventDefault(); mover(1); }}
    if (e.key === 'ArrowLeft') mover(-1);
    if (e.key.toLowerCase() === 'p') window.print();
  }});
  render();
</script>
</body>
</html>"""

    with open(saida, "w", encoding="utf-8") as f:
        f.write(html)
    return saida
