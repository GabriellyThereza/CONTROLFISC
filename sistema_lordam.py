"""
SISTEMA CONTROLFISC · Inteligência de Dados Fiscais (v1.0)
======================================================
Sistema local que integra as 3 fases em uma interface web:

  1. Upload dos XMLs de NF-e (arraste os arquivos)
  2. FASE 1 · Diagnóstico automático
  3. FASE 2 · Reparametrização do cadastro, com trilha de auditoria
  4. FASE 3 · Simulador de split payment
  5. Download de todos os entregáveis

100% Python padrão, nenhuma biblioteca externa, nenhum dado sai da máquina.

Uso:
  python3 sistema_lordam.py            # abre em http://localhost:8080
  python3 sistema_lordam.py 9000       # porta alternativa
"""
import sys
import os
import io
import json
import shutil
import zipfile
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler

# importa os módulos das fases
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "scripts"))
import auditor_nfe                      # noqa: E402
import saneador_nfe                     # noqa: E402
import simulador_split_payment as sim   # noqa: E402
from apresentador import gerar_apresentacao  # noqa: E402
from planilha import escrever_trilha       # noqa: E402
from homologacao import gerar_pacote       # noqa: E402
from cadastro import ler_cadastro, auditar_cadastro  # noqa: E402
from impacto import calcular as calcular_impacto     # noqa: E402

WORKSPACE = os.path.join(BASE, "workspace")
os.makedirs(WORKSPACE, exist_ok=True)

# ------------------------------------------------------------------ estilos
CSS = """
:root { --tinta:#14181F; --papel:#F7F6F2; --branco:#FFFFFF; --linha:#D8D5CC;
  --critico:#C43B2E; --ok:#2E7D4F; --neutro:#8A8F98; --ambar:#F2B84B;
  --suave:#EFEDE6; }
* { margin:0; padding:0; box-sizing:border-box; }
body { background:var(--suave); color:var(--tinta);
  font-family:-apple-system,"Segoe UI",system-ui,sans-serif; line-height:1.5;
  -webkit-font-smoothing:antialiased; }

/* ---- barra de título do app ---- */
.titlebar { background:var(--tinta); color:var(--papel); padding:0 20px; height:46px;
  display:flex; align-items:center; gap:14px; position:sticky; top:0; z-index:10; }
.titlebar .marca { font-weight:800; letter-spacing:-.01em; font-size:15px; }
.titlebar .marca span { color:var(--ambar); }
.titlebar .tag { font-family:ui-monospace,monospace; font-size:10px; letter-spacing:.14em;
  text-transform:uppercase; color:#9AA0A8; border:1px solid #363B44; padding:3px 8px; }
.titlebar .local { margin-left:auto; font-family:ui-monospace,monospace; font-size:10.5px;
  letter-spacing:.1em; color:#9AA0A8; display:flex; align-items:center; gap:7px; }
.ponto { width:7px; height:7px; border-radius:50%; background:var(--ok); }

.app { display:flex; align-items:stretch; min-height:calc(100vh - 46px); }
.lateral { flex:0 0 234px; }
.painel { flex:1 1 auto; }
@media (max-width:820px) { .app { display:block; } .lateral { display:none; } }

/* ---- lateral ---- */
.lateral { background:var(--tinta); color:var(--papel); padding:26px 20px; }
.lateral .titulo { font-family:ui-monospace,monospace; font-size:10px; letter-spacing:.16em;
  text-transform:uppercase; color:#6C7280; margin-bottom:16px; }
.etapa { display:flex; gap:12px; padding:11px 0; border-bottom:1px solid #262B33; }
.etapa:last-child { border-bottom:none; }
.etapa .n { font-family:ui-monospace,monospace; font-size:11px; color:var(--ambar);
  flex:0 0 20px; font-weight:700; padding-top:2px; }
.etapa .t { font-size:13.5px; font-weight:600; }
.etapa .d { font-size:11.5px; color:#8A8F98; margin-top:1px; line-height:1.35; }
.etapa.ativa .t { color:var(--ambar); }
.lateral .nota { margin-top:24px; padding-top:18px; border-top:1px solid #262B33;
  font-size:11.5px; color:#8A8F98; line-height:1.5; }
.lateral .nota b { color:var(--papel); }

/* ---- painel ---- */
.painel { padding:34px 40px 60px; max-width:940px; margin-left:auto; margin-right:auto; }
@media (max-width:820px) { .painel { padding:24px 18px 50px; } }
.eyebrow { font-family:ui-monospace,monospace; font-size:10.5px; letter-spacing:.16em;
  text-transform:uppercase; color:var(--neutro); }
h1 { font-size:clamp(24px,3.4vw,32px); font-weight:800; letter-spacing:-.025em; margin-top:5px; }
.chamada { color:var(--neutro); font-size:14.5px; margin-top:7px; max-width:60ch; }
h2 { font-size:11px; font-family:ui-monospace,monospace; letter-spacing:.16em;
  text-transform:uppercase; color:var(--neutro); margin:34px 0 12px;
  padding-bottom:7px; border-bottom:1px solid var(--linha); }

/* ---- dropzone ---- */
.drop { border:1.5px dashed #B9B5AA; border-radius:2px; padding:40px 22px; text-align:center;
  background:var(--branco); cursor:pointer; transition:border-color .12s, background .12s; }
.drop:hover { border-color:var(--tinta); }
.drop.arrastando { background:#FDF3D8; border-color:var(--ambar); border-style:solid; }
.drop .icone { font-size:26px; line-height:1; color:var(--neutro); }
.drop p { font-size:15px; margin-top:10px; }
.drop p b { font-weight:700; }
.drop small { color:var(--neutro); font-size:12px; display:block; margin-top:6px; }

/* ---- lista de arquivos ---- */
#lista:empty { display:none; }
#lista { margin-top:14px; border:1px solid var(--linha); background:var(--branco); }
.arq { display:flex; align-items:center; gap:11px; padding:9px 13px;
  border-bottom:1px solid var(--linha); font-size:13px; }
.arq:last-child { border-bottom:none; }
.arq .sel { font-family:ui-monospace,monospace; font-size:9.5px; font-weight:700;
  padding:2px 6px; color:var(--branco); background:var(--neutro); letter-spacing:.06em; }
.arq .sel.xml { background:var(--tinta); }
.arq .sel.zip { background:#5A6068; }
.arq .sel.csv { background:var(--ambar); color:var(--tinta); }
.arq .nome { flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.arq .tam { color:var(--neutro); font-family:ui-monospace,monospace; font-size:11.5px; }
.arq .x { cursor:pointer; color:var(--neutro); font-size:16px; line-height:1;
  padding:0 2px; border:none; background:none; }
.arq .x:hover { color:var(--critico); background:none; }
.resumo-arq { padding:9px 13px; background:var(--suave); font-family:ui-monospace,monospace;
  font-size:11.5px; color:var(--neutro); display:flex; justify-content:space-between; }

/* ---- campos ---- */
.campo { margin-top:20px; }
.campo label { display:block; font-family:ui-monospace,monospace; font-size:10px;
  letter-spacing:.14em; text-transform:uppercase; color:var(--neutro); margin-bottom:6px; }
.campo label small { text-transform:none; letter-spacing:0; font-size:11.5px; }
.campo input { width:100%; padding:12px 14px; border:1.5px solid var(--linha);
  background:var(--branco); font-family:inherit; font-size:14.5px; color:var(--tinta); }
.campo input:focus { outline:none; border-color:var(--tinta); }

/* ---- botões ---- */
button, .btn { background:var(--tinta); color:var(--papel); border:none; padding:13px 24px;
  font-family:ui-monospace,monospace; font-size:12.5px; font-weight:700; letter-spacing:.09em;
  text-transform:uppercase; cursor:pointer; text-decoration:none; display:inline-block;
  transition:background .12s; }
button:hover:not(:disabled), .btn:hover { background:#2A3038; }
button:disabled { background:#C6C3BB; cursor:not-allowed; }
.btn.sec { background:var(--branco); color:var(--tinta); border:1.5px solid var(--linha); }
.btn.sec:hover { background:var(--branco); border-color:var(--tinta); }
.btn.ambar { background:var(--ambar); color:var(--tinta); }
.btn.ambar:hover { background:#FFD37A; }
.acoes { display:flex; gap:10px; flex-wrap:wrap; margin:20px 0 0; align-items:center; }
.acoes .dica { font-size:12px; color:var(--neutro); }

/* ---- progresso ---- */
#progresso { display:none; margin-top:20px; border:1.5px solid var(--tinta); background:var(--branco); }
#progresso.on { display:block; }
.barra { height:3px; background:var(--suave); overflow:hidden; }
.barra i { display:block; height:100%; width:35%; background:var(--ambar);
  animation:desliza 1.1s ease-in-out infinite; }
@keyframes desliza { 0%{transform:translateX(-100%)} 100%{transform:translateX(385%)} }
.passos { padding:16px 18px; }
.passo { display:flex; gap:11px; align-items:center; font-size:13.5px; padding:5px 0;
  color:var(--neutro); }
.passo.feito { color:var(--tinta); }
.passo.feito .bola { background:var(--ok); border-color:var(--ok); }
.passo.agora { color:var(--tinta); font-weight:600; }
.passo.agora .bola { border-color:var(--ambar); background:var(--ambar); }
.bola { width:9px; height:9px; border-radius:50%; border:1.5px solid var(--linha); flex:0 0 9px; }
.cron { margin-left:auto; font-family:ui-monospace,monospace; font-size:11.5px; color:var(--neutro); }

/* ---- avisos e cartões ---- */
.aviso { background:var(--tinta); color:var(--papel); padding:13px 17px;
  font-size:12.8px; margin:24px 0 0; line-height:1.5; }
.aviso b { color:var(--ambar); }
.carimbo { display:grid; grid-template-columns:1fr 1fr; gap:1px; background:var(--linha);
  border:1.5px solid var(--tinta); margin:18px 0; }
.celula { background:var(--branco); padding:16px 18px; }
.rotulo { font-family:ui-monospace,monospace; font-size:10px; letter-spacing:.14em;
  text-transform:uppercase; color:var(--neutro); }
.valor { font-size:clamp(21px,4vw,28px); font-weight:800; margin-top:4px;
  font-variant-numeric:tabular-nums; letter-spacing:-.02em; }
.valor.risco { color:var(--critico); } .valor.bom { color:var(--ok); }
.sub { font-size:12px; color:var(--neutro); margin-top:2px; }

table { width:100%; border-collapse:collapse; font-size:13.5px; background:var(--branco); }
th { text-align:left; font-family:ui-monospace,monospace; font-size:10px; letter-spacing:.12em;
  text-transform:uppercase; color:var(--neutro); border-bottom:1.5px solid var(--tinta); padding:9px 10px; }
td { padding:10px; border-bottom:1px solid var(--linha); }
tr:last-child td { border-bottom:none; }
th.num, td.num { text-align:right; font-variant-numeric:tabular-nums; font-weight:600; }
.vazio { padding:26px; text-align:center; color:var(--neutro); font-size:13.5px;
  background:var(--branco); border:1px dashed var(--linha); }

.destaque-apresentacao { background:var(--tinta); color:var(--papel); padding:22px 24px;
  margin:24px 0 6px; display:flex; align-items:center; justify-content:space-between;
  gap:18px; flex-wrap:wrap; }
.destaque-apresentacao .rotulo { color:var(--ambar); }
.titulo-dest { font-size:22px; font-weight:800; letter-spacing:-.025em; margin-top:3px; }
.destaque-apresentacao .sub { color:#C9CCD3; }
footer { margin-top:46px; border-top:1px solid var(--linha); padding-top:13px;
  font-family:ui-monospace,monospace; font-size:10.5px; color:var(--neutro);
  display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; }
.hist td a { color:var(--tinta); font-weight:600; }
.homolog { border:1.5px solid var(--ambar); background:#FFFCF3; padding:20px 22px;
  margin:0 0 20px; display:flex; align-items:center; justify-content:space-between;
  gap:18px; flex-wrap:wrap; }
.homolog .rotulo { font-family:ui-monospace,monospace; font-size:10px; letter-spacing:.14em;
  text-transform:uppercase; color:#8A5A00; }
.homolog .titulo-dest { font-size:20px; font-weight:800; letter-spacing:-.02em; margin-top:3px; }
.homolog .sub { font-size:13px; color:#5A5F68; margin-top:5px; max-width:60ch; line-height:1.5; }

/* ---- veredito ---- */
.veredito { border:1.5px solid var(--tinta); background:var(--branco); margin:22px 0 6px; }
.veredito .corpo { padding:22px 24px 18px; }
.veredito .cifra { font-size:clamp(34px,6vw,48px); text-align:left; font-weight:800; letter-spacing:-.035em;
  color:var(--critico); line-height:1; font-variant-numeric:tabular-nums; }
.veredito .frase { font-size:15.5px; margin-top:8px; max-width:62ch; }
.veredito .frase b { font-weight:700; }
.trilho { display:flex; height:26px; font-family:ui-monospace,monospace; font-size:10px;
  font-weight:700; letter-spacing:.1em; color:#fff; }
.trilho .ok { background:var(--ok); display:flex; align-items:center; padding-left:10px; }
.trilho .mau { background:var(--critico); display:flex; align-items:center;
  justify-content:flex-end; padding-right:10px; }

/* ---- cartão de fase ---- */
.fase-cartao { border:1.5px solid var(--tinta); background:var(--branco); margin-bottom:20px; }
.fase-cab { background:var(--tinta); color:var(--papel); padding:11px 18px;
  display:flex; align-items:center; gap:12px; }
.fase-cab .badge { font-family:ui-monospace,monospace; font-size:11px; font-weight:700;
  color:var(--ambar); letter-spacing:.1em; }
.fase-cab .nome { font-size:14px; font-weight:700; letter-spacing:-.01em; }
.fase-cab .pill { margin-left:auto; font-family:ui-monospace,monospace; font-size:9.5px;
  letter-spacing:.12em; text-transform:uppercase; border:1px solid #3A404A;
  color:#9AA0A8; padding:3px 9px; }
.fase-cab .pill.alerta { border-color:var(--ambar); color:var(--ambar); }
.fase-cab .pill.bom { border-color:var(--ok); color:#7FD3A3; }
.fase-corpo { display:flex; }
.kpi { flex:1; padding:17px 20px; border-right:1px solid var(--linha); }
.kpi:last-child { border-right:none; }
.kpi .rotulo { font-family:ui-monospace,monospace; font-size:9.5px; letter-spacing:.13em;
  text-transform:uppercase; color:var(--neutro); }
.kpi .valor { font-size:26px; font-weight:800; margin-top:5px; letter-spacing:-.025em;
  font-variant-numeric:tabular-nums; }
.kpi .valor.risco { color:var(--critico); } .kpi .valor.bom { color:var(--ok); }
.kpi .valor.neutro { color:var(--linha); }
.kpi-vazio { background:#FCFBF9; }
.kpi-vazio .sub { color:var(--neutro); line-height:1.4; }
.kpi .sub { font-size:11.5px; color:var(--neutro); margin-top:3px; }
.fase-rodape { border-top:1px solid var(--linha); padding:13px 18px; display:flex;
  gap:9px; flex-wrap:wrap; background:#FCFBF9; }
.fase-rodape .link { font-family:ui-monospace,monospace; font-size:11px; font-weight:700;
  letter-spacing:.08em; text-transform:uppercase; color:var(--tinta); text-decoration:none;
  border-bottom:1.5px solid var(--linha); padding-bottom:2px; }
.fase-rodape .link:hover { border-color:var(--tinta); }

/* ---- entregáveis ---- */
.entrega { border:1px solid var(--linha); background:var(--branco); }
.linha-e { display:flex; align-items:center; gap:13px; padding:11px 15px;
  border-bottom:1px solid var(--linha); font-size:13.5px; }
.linha-e:last-child { border-bottom:none; }
.linha-e .tipo { font-family:ui-monospace,monospace; font-size:9px; font-weight:700;
  letter-spacing:.06em; padding:3px 7px; color:#fff; background:var(--neutro); flex:0 0 auto; }
.linha-e .tipo.html { background:var(--tinta); }
.linha-e .tipo.xlsx { background:var(--ok); }
.linha-e .tipo.csv  { background:#5A6068; }
.linha-e .tipo.json { background:#8A8F98; }
.linha-e .tipo.zip  { background:var(--ambar); color:var(--tinta); }
.linha-e .desc { flex:1; }
.linha-e .desc small { display:block; color:var(--neutro); font-size:11.5px; margin-top:1px; }
.linha-e a { color:var(--tinta); font-weight:600; text-decoration:none;
  font-family:ui-monospace,monospace; font-size:11px; letter-spacing:.08em; text-transform:uppercase; }
.linha-e a:hover { text-decoration:underline; }

"""

PAGINA_HOME = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>ControlFisc</title>
<style>{css}</style></head>
<body>

<div class="titlebar">
  <div class="marca">CONTROLFISC</div>
  <div class="tag">Inteligência de Dados Fiscais</div>
  <div class="local"><span class="ponto"></span> EXECUÇÃO LOCAL · NENHUM DADO SAI DESTA MÁQUINA</div>
</div>

<div class="app">
  <aside class="lateral">
    <div class="titulo">Metodologia</div>
    <div class="etapa ativa">
      <div class="n">01</div>
      <div><div class="t">Diagnóstico</div>
        <div class="d">Auditoria de 100% dos documentos e do cadastro do ERP</div></div>
    </div>
    <div class="etapa">
      <div class="n">02</div>
      <div><div class="t">Reparametrização</div>
        <div class="d">Correção na origem, com trilha de auditoria</div></div>
    </div>
    <div class="etapa">
      <div class="n">03</div>
      <div><div class="t">Split Payment</div>
        <div class="d">Projeção do impacto no capital de giro</div></div>
    </div>
    <div class="nota">O erro não nasce na nota.<br><b>Nasce no cadastro.</b></div>
  </aside>

  <main class="painel">
    <div class="eyebrow">Nova análise</div>
    <h1>Carregue a base do cliente</h1>
    <p class="chamada">Auditamos todos os documentos, construímos a trilha de auditoria e
      projetamos o impacto do split payment, em segundos, sem que nada saia deste computador.</p>

    <div class="drop" id="drop">
      <div class="icone">↑</div>
      <p><b>Arraste os arquivos aqui</b> ou clique para selecionar</p>
      <small>XMLs de NF-e · .zip com a base completa · .csv do cadastro do ERP</small>
      <input type="file" id="arquivos" multiple accept=".xml,.zip,.csv" style="display:none">
    </div>
    <div id="lista"></div>

    <div class="campo">
      <label for="cliente">Nome do cliente <small>(aparece na apresentação executiva)</small></label>
      <input type="text" id="cliente" placeholder="Ex.: Distribuidora Alfa Ltda" autocomplete="off">
    </div>

    <div class="acoes">
      <button id="executar" disabled>Executar as 3 fases</button>
      <span class="dica" id="dica">Selecione ao menos um XML ou .zip</span>
    </div>

    <div id="progresso">
      <div class="barra"><i></i></div>
      <div class="passos">
        <div class="passo" data-p="0"><span class="bola"></span> Lendo e validando os documentos</div>
        <div class="passo" data-p="1"><span class="bola"></span> Auditando a base (regras R00–R05)</div>
        <div class="passo" data-p="2"><span class="bola"></span> Cruzando cadastro do ERP × notas emitidas</div>
        <div class="passo" data-p="3"><span class="bola"></span> Saneando em cópia e gerando a trilha</div>
        <div class="passo" data-p="4"><span class="bola"></span> Projetando o split payment e o impacto</div>
        <div class="passo" data-p="5"><span class="bola"></span> Montando a apresentação executiva
          <span class="cron" id="cron">0s</span></div>
      </div>
    </div>

    <div class="aviso"><b>LGPD:</b> confirme o NDA assinado antes de carregar dados de clientes.
      Toda correção nasce <b>pendente de homologação</b> pelo tributarista parceiro.</div>

    <h2>Histórico de análises</h2>
    {historico}

    <footer><span>CONTROLFISC</span><span>ZERO DEPENDÊNCIAS · PYTHON STDLIB</span></footer>
  </main>
</div>

<script>
const drop = document.getElementById('drop');
const input = document.getElementById('arquivos');
const lista = document.getElementById('lista');
const btn = document.getElementById('executar');
const dica = document.getElementById('dica');
const prog = document.getElementById('progresso');
let arquivos = [];

drop.onclick = () => input.click();
drop.ondragover = e => {{ e.preventDefault(); drop.classList.add('arrastando'); }};
drop.ondragleave = () => drop.classList.remove('arrastando');
drop.ondrop = e => {{ e.preventDefault(); drop.classList.remove('arrastando');
  adicionar(e.dataTransfer.files); }};
input.onchange = () => adicionar(input.files);

function tamanho(b) {{
  if (b < 1024) return b + ' B';
  if (b < 1048576) return (b/1024).toFixed(0) + ' KB';
  return (b/1048576).toFixed(1) + ' MB';
}}

function adicionar(fs) {{
  for (const f of fs) {{
    if (!/\.(xml|zip|csv)$/i.test(f.name)) continue;
    if (arquivos.some(a => a.name === f.name && a.size === f.size)) continue;
    arquivos.push(f);
  }}
  render();
}}

function remover(i) {{ arquivos.splice(i, 1); render(); }}

function render() {{
  lista.innerHTML = '';
  if (!arquivos.length) {{
    btn.disabled = true; dica.textContent = 'Selecione ao menos um XML ou .zip';
    return;
  }}
  const mostrar = arquivos.slice(0, 6);
  mostrar.forEach((f, i) => {{
    const ext = f.name.split('.').pop().toLowerCase();
    const div = document.createElement('div');
    div.className = 'arq';
    div.innerHTML = '<span class="sel ' + ext + '">' + ext.toUpperCase() + '</span>' +
      '<span class="nome"></span><span class="tam">' + tamanho(f.size) + '</span>';
    div.querySelector('.nome').textContent = f.name;
    const x = document.createElement('button');
    x.className = 'x'; x.textContent = '×'; x.title = 'Remover';
    x.onclick = () => remover(i);
    div.appendChild(x);
    lista.appendChild(div);
  }});
  const nXml = arquivos.filter(f => /\.xml$/i.test(f.name)).length;
  const nZip = arquivos.filter(f => /\.zip$/i.test(f.name)).length;
  const nCsv = arquivos.filter(f => /\.csv$/i.test(f.name)).length;
  const r = document.createElement('div');
  r.className = 'resumo-arq';
  const partes = [];
  if (nXml) partes.push(nXml + ' XML');
  if (nZip) partes.push(nZip + ' ZIP');
  if (nCsv) partes.push(nCsv + ' cadastro');
  r.innerHTML = '<span>' + arquivos.length + ' arquivo(s) · ' + partes.join(' · ') + '</span>';
  if (arquivos.length > 6) r.innerHTML += '<span>+' + (arquivos.length - 6) + ' não exibidos</span>';
  lista.appendChild(r);

  btn.disabled = (nXml + nZip) === 0;
  dica.textContent = nCsv ? 'Cadastro do ERP incluído, o cruzamento será feito'
                          : 'Sem cadastro do ERP: adicione o .csv para cruzar cadastro × nota';
}}

btn.onclick = async () => {{
  btn.disabled = true; btn.textContent = 'Processando…'; dica.textContent = '';
  prog.classList.add('on');
  const passos = [...document.querySelectorAll('.passo')];
  let atual = 0, t0 = Date.now();
  passos[0].classList.add('agora');
  const cron = document.getElementById('cron');
  const relogio = setInterval(() => {{
    cron.textContent = Math.round((Date.now() - t0) / 1000) + 's';
  }}, 250);
  const avanca = setInterval(() => {{
    if (atual < passos.length - 1) {{
      passos[atual].classList.remove('agora'); passos[atual].classList.add('feito');
      passos[++atual].classList.add('agora');
    }}
  }}, 900);

  const fd = new FormData();
  fd.append('cliente', document.getElementById('cliente').value.trim());
  arquivos.forEach(f => fd.append('arquivos', f, f.name));
  try {{
    const r = await fetch('/executar', {{ method:'POST', body: fd }});
    clearInterval(avanca); clearInterval(relogio);
    if (r.ok) {{
      passos.forEach(p => {{ p.classList.remove('agora'); p.classList.add('feito'); }});
      window.location = await r.text();
    }} else {{ throw new Error(await r.text()); }}
  }} catch (e) {{
    clearInterval(avanca); clearInterval(relogio);
    prog.classList.remove('on');
    alert('Erro: ' + e.message);
    btn.disabled = false; btn.textContent = 'Executar as 3 fases';
    render();
  }}
}};
render();
</script>
</body></html>"""

PAGINA_RESULTADO = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>Resultado · {id}</title><style>{css}</style></head>
<body>
<div class="titlebar">
  <div class="marca">CONTROLFISC</div>
  <div class="tag">Análise {id}</div>
  <div class="local"><span class="ponto"></span> EXECUÇÃO LOCAL · NENHUM DADO SAI DESTA MÁQUINA</div>
</div>
<div class="app">
<main class="painel">
  <div class="eyebrow">{n_docs} documentos processados · 3 fases concluídas</div>
  <h1>O que a base do cliente revelou</h1>

  <div class="veredito">
    <div class="corpo">
      <div class="cifra">{pct_risco}%</div>
      <div class="frase">das notas emitidas apresentam inconsistência que
        <b>impede a emissão a partir de 03/08/2026</b> ou expõe a empresa ao cruzamento
        eletrônico de 2027. São <b>{n_risco} de {n_docs} documentos</b>, {valor_risco} em faturamento.</div>
    </div>
    <div class="trilho">
      <div class="ok" style="width:{pct_pre_ok}%">CONFORME {pct_pre_ok}%</div>
      <div class="mau" style="width:{pct_risco}%">EM RISCO {pct_risco}%</div>
    </div>
  </div>

  <div class="destaque-apresentacao">
    <div>
      <div class="rotulo">Entregável principal</div>
      <div class="titulo-dest">Apresentação executiva</div>
      <div class="sub">Os números reais desta análise · pronta para projetar na reunião</div>
    </div>
    <a class="btn ambar" href="apresentacao_executiva.html" target="_blank">Abrir apresentação</a>
  </div>

  <h2>As três fases</h2>

  <div class="fase-cartao">
    <div class="fase-cab">
      <span class="badge">FASE 1</span><span class="nome">Diagnóstico</span>
      <span class="pill alerta">Exposição identificada</span>
    </div>
    <div class="fase-corpo">
      <div class="kpi"><div class="rotulo">Notas em risco</div>
        <div class="valor risco">{n_risco}</div><div class="sub">de {n_docs} documentos auditados</div></div>
      <div class="kpi"><div class="rotulo">Faturamento exposto</div>
        <div class="valor">{valor_risco}</div><div class="sub">{pct_valor}% do total emitido</div></div>
      {kpi_cadastro}
    </div>
    <div class="fase-rodape">
      <a class="link" href="fase1_diagnostico.html" target="_blank">Abrir dashboard →</a>
    </div>
  </div>

  <div class="fase-cartao">
    <div class="fase-cab">
      <span class="badge">FASE 2</span><span class="nome">Reparametrização do cadastro</span>
      <span class="pill">Pendente de homologação</span>
    </div>
    <div class="fase-corpo">
      <div class="kpi"><div class="rotulo">Correções propostas</div>
        <div class="valor">{n_correcoes}</div><div class="sub">com motivo e fundamento registrados</div></div>
      <div class="kpi"><div class="rotulo">Conformidade simulada</div>
        <div class="valor bom">{pct_pos}%</div><div class="sub">antes da correção: {pct_pre_ok}%</div></div>
    </div>
    <div class="fase-rodape">
      <a class="link" href="fase2_pos_saneamento.html" target="_blank">Dashboard pós-correção →</a>
      <a class="link" href="trilha_auditoria.xlsx">Trilha em Excel ↓</a>
    </div>
  </div>

  <div class="homolog">
    <div>
      <div class="rotulo">Próximo passo obrigatório</div>
      <div class="titulo-dest">Enviar ao tributarista</div>
      <div class="sub">Nenhuma correção é definitiva sem homologação (ADR-005).
        O pacote agrupa as {n_correcoes} correções em classes de decisão e funciona
        offline, basta anexar ao e-mail.</div>
    </div>
    <a class="btn ambar" href="pacote_homologacao.html" target="_blank">Abrir pacote</a>
  </div>

  <div class="fase-cartao">
    <div class="fase-cab">
      <span class="badge">FASE 3</span><span class="nome">Split Payment · projeção 2027</span>
      <span class="pill">Premissas declaradas</span>
    </div>
    <div class="fase-corpo">
      <div class="kpi"><div class="rotulo">Imposto retido por mês</div>
        <div class="valor risco">{imp_mes}</div><div class="sub">deixa de transitar pela conta</div></div>
      <div class="kpi"><div class="rotulo">Capital de giro a repor</div>
        <div class="valor">{capital}</div><div class="sub">IVA 26,5% · float 30 dias</div></div>
    </div>
    <div class="fase-rodape">
      <a class="link" href="fase3_split_payment.html" target="_blank">Abrir simulador →</a>
    </div>
  </div>

  <h2>A conversa com o CFO</h2>
  <div class="fase-cartao">
    <div class="fase-corpo">
      <div class="kpi"><div class="rotulo">Exposição estimada</div>
        <div class="valor risco">{exposicao}</div><div class="sub">faturamento travado + glosa estimada</div></div>
      <div class="kpi"><div class="rotulo">Exposição ÷ investimento</div>
        <div class="valor">{retorno_x}×</div><div class="sub">premissas e limites na apresentação</div></div>
    </div>
  </div>

  <h2>Entregáveis</h2>
  <div class="entrega">
    <div class="linha-e"><span class="tipo html">HTML</span>
      <div class="desc">Apresentação executiva<small>Slides com os números desta análise</small></div>
      <a href="apresentacao_executiva.html" target="_blank">Abrir</a></div>
    <div class="linha-e"><span class="tipo html">HTML</span>
      <div class="desc">Dashboard do diagnóstico<small>Com botão de exportar em PDF</small></div>
      <a href="fase1_diagnostico.html" target="_blank">Abrir</a></div>
    <div class="linha-e"><span class="tipo xlsx">XLSX</span>
      <div class="desc">Trilha de auditoria<small>Resumo, trilha completa e metodologia</small></div>
      <a href="trilha_auditoria.xlsx">Baixar</a></div>
    <div class="linha-e"><span class="tipo csv">CSV</span>
      <div class="desc">Trilha de auditoria<small>Para importar no ERP ou no Excel</small></div>
      <a href="trilha_auditoria.csv">Baixar</a></div>
    <div class="linha-e"><span class="tipo json">JSON</span>
      <div class="desc">Auditoria e impacto<small>Dados brutos para integração</small></div>
      <a href="auditoria_pre.json">Abrir</a></div>
    <div class="linha-e"><span class="tipo zip">ZIP</span>
      <div class="desc">Pacote completo<small>Tudo acima, mais os XMLs corrigidos</small></div>
      <a href="entregaveis.zip">Baixar</a></div>
  </div>

  <div class="acoes"><a class="btn sec" href="/">Nova análise</a></div>

  <footer><span>CONTROLFISC</span><span>ANÁLISE {id}</span></footer>
</main></div>
</body></html>"""


# ---------------------------------------------------------------- multipart
def parse_multipart(corpo, content_type):
    """Parser multipart mínimo (stdlib pura). Retorna ([(nome_arquivo, bytes)], {campo: valor})."""
    boundary = content_type.split("boundary=")[1].strip().encode()
    partes = corpo.split(b"--" + boundary)
    arquivos, campos = [], {}
    for parte in partes:
        if b'name="' not in parte:
            continue
        cab, _, dados = parte.partition(b"\r\n\r\n")
        dados = dados.rstrip(b"\r\n-")
        if b"filename=" in cab:
            nome = cab.split(b'filename="')[1].split(b'"')[0].decode("utf-8", "ignore")
            if nome:
                arquivos.append((os.path.basename(nome), dados))
        else:
            campo = cab.split(b'name="')[1].split(b'"')[0].decode("utf-8", "ignore")
            campos[campo] = dados.decode("utf-8", "ignore").strip()
    return arquivos, campos


# ---------------------------------------------------------------- pipeline
def rodar_pipeline(arquivos, cliente=None):
    """Executa as 3 fases. Retorna (id_analise, resumo)."""
    id_analise = datetime.now().strftime("%Y%m%d-%H%M%S")
    pasta = os.path.join(WORKSPACE, id_analise)
    seq = 1
    while os.path.exists(pasta):
        seq += 1
        pasta = os.path.join(WORKSPACE, f"{id_analise}-{seq}")
    id_analise = os.path.basename(pasta)
    entrada = os.path.join(pasta, "entrada")
    saneados = os.path.join(pasta, "saneados")
    os.makedirs(entrada)
    os.makedirs(saneados)

    # grava entrada (expande zips) e separa o cadastro do ERP
    csv_cadastro = None
    for nome, dados in arquivos:
        if nome.lower().endswith(".csv"):
            csv_cadastro = dados
            continue
        if nome.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(dados)) as z:
                for info in z.infolist():
                    if info.filename.lower().endswith(".xml") and not info.is_dir():
                        alvo = os.path.join(entrada, os.path.basename(info.filename))
                        with open(alvo, "wb") as f:
                            f.write(z.read(info))
        elif nome.lower().endswith(".xml"):
            with open(os.path.join(entrada, nome), "wb") as f:
                f.write(dados)

    xmls = [os.path.join(entrada, f) for f in sorted(os.listdir(entrada)) if f.endswith(".xml")]
    if not xmls:
        shutil.rmtree(pasta)
        raise ValueError("Nenhum XML de NF-e encontrado nos arquivos enviados.")

    # FASE 1
    res_pre = auditor_nfe.consolidar([auditor_nfe.auditar_nota(x) for x in xmls])
    auditor_nfe.gerar_dashboard(res_pre, os.path.join(pasta, "fase1_diagnostico.html"))
    with open(os.path.join(pasta, "auditoria_pre.json"), "w", encoding="utf-8") as f:
        json.dump(res_pre, f, ensure_ascii=False, indent=2)

    # FASE 1b · cadastro do ERP (opcional)
    res_cadastro = None
    if csv_cadastro:
        itens = ler_cadastro(csv_cadastro)
        if itens:
            emissoes = auditor_nfe.coletar_emissoes(entrada)
            res_cadastro = auditar_cadastro(itens, emissoes)
            with open(os.path.join(pasta, "auditoria_cadastro.json"), "w", encoding="utf-8") as f:
                res_serial = dict(res_cadastro)
                res_serial["achados"] = [list(a) for a in res_cadastro["achados"]]
                json.dump(res_serial, f, ensure_ascii=False, indent=2)

    # FASE 2
    trilha = []
    for x in xmls:
        saneador_nfe.sanear_arquivo(x, saneados, trilha)
    import csv as _csv
    caminho_trilha = os.path.join(pasta, "trilha_auditoria.csv")
    # utf-8-sig + ";" => abre corretamente no Excel pt-BR
    with open(caminho_trilha, "w", newline="", encoding="utf-8-sig") as f:
        w = _csv.DictWriter(f, fieldnames=["timestamp", "arquivo", "numero_nf", "valor_nf",
                                           "regra", "campo", "valor_antes", "valor_depois",
                                           "motivo", "fundamento",
                                           "status", "homologado_por"],
                            delimiter=";")
        w.writeheader()
        w.writerows(trilha)
    # planilha formatada (entregável ao cliente)
    escrever_trilha(os.path.join(pasta, "trilha_auditoria.xlsx"), trilha, cliente=cliente)

    # pacote de homologação, o instrumento da ADR-005
    gerar_pacote(trilha, os.path.join(pasta, "pacote_homologacao.html"),
                 cliente=cliente, analise=id_analise)

    xmls_pos = [os.path.join(saneados, f) for f in sorted(os.listdir(saneados)) if f.endswith(".xml")]
    res_pos = auditor_nfe.consolidar([auditor_nfe.auditar_nota(x) for x in xmls_pos])
    auditor_nfe.gerar_dashboard(res_pos, os.path.join(pasta, "fase2_pos_saneamento.html"))

    # FASE 3
    por_mes, por_cliente = sim.coletar(saneados)
    fat, imp_mes, capital = sim.gerar_dashboard(
        por_mes, por_cliente, sim.ALIQUOTA_IVA, sim.DIAS_FLOAT_ATUAL,
        os.path.join(pasta, "fase3_split_payment.html"))

    # IMPACTO FINANCEIRO, consequência de não corrigir e retorno da correção
    impacto = calcular_impacto(res_pre, res_cadastro)
    with open(os.path.join(pasta, "impacto.json"), "w", encoding="utf-8") as f:
        json.dump(impacto, f, ensure_ascii=False, indent=2)

    # APRESENTAÇÃO EXECUTIVA, consolida diagnóstico, decisão e projeção
    gerar_apresentacao(
        res_pre, res_pos, trilha,
        {"imposto_mensal": imp_mes, "capital": capital,
         "aliquota": sim.ALIQUOTA_IVA, "dias_float": sim.DIAS_FLOAT_ATUAL},
        os.path.join(pasta, "apresentacao_executiva.html"),
        cliente=cliente, res_cadastro=res_cadastro, imp=impacto,
    )

    # pacote de entregáveis
    with zipfile.ZipFile(os.path.join(pasta, "entregaveis.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for arq in ["apresentacao_executiva.html", "fase1_diagnostico.html", "auditoria_pre.json",
                    "impacto.json", "trilha_auditoria.xlsx", "trilha_auditoria.csv", "pacote_homologacao.html",
                    "fase2_pos_saneamento.html", "fase3_split_payment.html",
                    "auditoria_cadastro.json"]:
            caminho_arq = os.path.join(pasta, arq)
            if os.path.isfile(caminho_arq):
                z.write(caminho_arq, arq)
        for x in xmls_pos:
            z.write(x, os.path.join("xmls_saneados", os.path.basename(x)))

    resumo = {
        "id": id_analise, "n_docs": res_pre["total_notas"],
        "n_risco": res_pre["notas_com_problema"], "pct_risco": res_pre["pct_risco"],
        "valor_risco": auditor_nfe.brl(res_pre["valor_em_risco_rejeicao"]),
        "pct_valor": res_pre["pct_valor_risco"],
        "n_correcoes": len(trilha),
        "pct_pos": round(100 - res_pos["pct_risco"], 1),
        "pct_pre_ok": round(100 - res_pre["pct_risco"], 1),
        "imp_mes": sim.brl(imp_mes), "capital": sim.brl(capital),
        "exposicao": auditor_nfe.brl(impacto["exposicao_total"]),
        "retorno_x": impacto["retorno_x"],
        "itens_cadastro": res_cadastro["total_itens"] if res_cadastro else 0,
        "pct_cadastro": res_cadastro["pct_itens_risco"] if res_cadastro else 0,
        "kpi_cadastro": (
            '<div class="kpi"><div class="rotulo">Itens de cadastro com achado</div>'
            f'<div class="valor risco">{res_cadastro["pct_itens_risco"]}%</div>'
            f'<div class="sub">{res_cadastro["total_itens"]} itens auditados · onde o erro nasce</div></div>'
            if res_cadastro else
            '<div class="kpi kpi-vazio"><div class="rotulo">Itens de cadastro</div>'
            '<div class="valor neutro">-</div>'
            '<div class="sub">Cadastro do ERP não enviado.<br>Envie o .csv para cruzar cadastro × nota.</div></div>'
        ),
    }
    with open(os.path.join(pasta, "resumo.json"), "w", encoding="utf-8") as f:
        json.dump(resumo, f, ensure_ascii=False, indent=2)
    return id_analise, resumo


def historico_html():
    linhas = ""
    for id_a in sorted(os.listdir(WORKSPACE), reverse=True)[:10]:
        rj = os.path.join(WORKSPACE, id_a, "resumo.json")
        if not os.path.isfile(rj):
            continue
        with open(rj, encoding="utf-8") as f:
            r = json.load(f)
        linhas += (f"<tr><td><a href='/analise/{r['id']}/'>{r['id']}</a></td>"
                   f"<td class='num'>{r['n_docs']}</td>"
                   f"<td class='num'>{r['pct_risco']}%</td>"
                   f"<td class='num'>{r['valor_risco']}</td></tr>")
    if not linhas:
        return "<p style='color:var(--neutro);font-size:13px'>Nenhuma análise executada ainda.</p>"
    return ("<table class='hist'><tr><th>Análise</th><th class='num'>Docs</th>"
            "<th class='num'>Risco</th><th class='num'>Exposição</th></tr>" + linhas + "</table>")


# ---------------------------------------------------------------- servidor
class Handler(BaseHTTPRequestHandler):
    def _resp(self, corpo, ctype="text/html; charset=utf-8", status=200, download=None):
        if isinstance(corpo, str):
            corpo = corpo.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(corpo)))
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if self.path == "/":
            return self._resp(PAGINA_HOME.format(css=CSS, historico=historico_html()))
        if self.path.startswith("/analise/"):
            partes = self.path.strip("/").split("/")
            id_a = partes[1]
            pasta = os.path.join(WORKSPACE, id_a)
            if not os.path.isdir(pasta):
                return self._resp("Análise não encontrada", status=404)
            arquivo = partes[2] if len(partes) > 2 and partes[2] else None
            if not arquivo:
                with open(os.path.join(pasta, "resumo.json"), encoding="utf-8") as f:
                    r = json.load(f)
                return self._resp(PAGINA_RESULTADO.format(css=CSS, **r))
            caminho = os.path.join(pasta, os.path.basename(arquivo))
            if not os.path.isfile(caminho):
                return self._resp("Arquivo não encontrado", status=404)
            with open(caminho, "rb") as f:
                dados = f.read()
            if arquivo.endswith(".html"):
                return self._resp(dados)
            if arquivo.endswith(".csv"):
                return self._resp(dados, "text/csv", download=arquivo)
            if arquivo.endswith(".xlsx"):
                return self._resp(dados, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                  download=arquivo)
            if arquivo.endswith(".zip"):
                return self._resp(dados, "application/zip", download=f"entregaveis_{id_a}.zip")
            return self._resp(dados, "application/octet-stream", download=arquivo)
        return self._resp("Não encontrado", status=404)

    def do_POST(self):
        if self.path != "/executar":
            return self._resp("Não encontrado", status=404)
        try:
            tamanho = int(self.headers.get("Content-Length", 0))
            corpo = self.rfile.read(tamanho)
            arquivos, campos = parse_multipart(corpo, self.headers.get("Content-Type", ""))
            id_a, _ = rodar_pipeline(arquivos, cliente=campos.get("cliente") or None)
            return self._resp(f"/analise/{id_a}/", "text/plain; charset=utf-8")
        except Exception as e:
            return self._resp(str(e), "text/plain; charset=utf-8", status=400)

    def log_message(self, fmt, *args):
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {fmt % args}")


def main():
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print("=" * 56)
    print("  SISTEMA CONTROLFISC · Inteligência de Dados Fiscais v1.0")
    print(f"  Acesse: http://localhost:{porta}")
    print("  (Ctrl+C para encerrar, nenhum dado sai desta máquina)")
    print("=" * 56)
    HTTPServer(("127.0.0.1", porta), Handler).serve_forever()


if __name__ == "__main__":
    main()
