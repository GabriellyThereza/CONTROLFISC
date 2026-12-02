const pptxgen = require("pptxgenjs");

// Identidade ControlFisc (mesma dos dashboards)
const TINTA = "14181F", PAPEL = "F7F6F2", BRANCO = "FFFFFF";
const CRITICO = "C43B2E", OK = "2E7D4F", AMBAR = "F2B84B", NEUTRO = "8A8F98", LINHA = "D8D5CC";
const HFONT = "Cambria", BFONT = "Calibri";

let p = new pptxgen();
p.layout = "LAYOUT_16x9";
p.author = "ControlFisc";
p.title = "Inteligência de Dados para a Transição Tributária";

const W = 10, H = 5.625;

function rodape(s, num, escuro = false) {
  s.addText("CONTROLFISC", { x: 0.5, y: H - 0.42, w: 4, h: 0.3, fontSize: 9,
    fontFace: BFONT, color: escuro ? NEUTRO : NEUTRO, charSpacing: 3 });
  s.addText(String(num).padStart(2, "0"), { x: W - 1.0, y: H - 0.42, w: 0.5, h: 0.3,
    fontSize: 9, fontFace: BFONT, color: NEUTRO, align: "right" });
}

// célula do "carimbo" (motivo visual da marca)
function celula(s, x, y, w, h, rotulo, valor, sub, corValor = TINTA, fundo = BRANCO) {
  s.addShape(p.shapes.RECTANGLE, { x, y, w, h, fill: { color: fundo },
    line: { color: TINTA, width: 1.5 } });
  s.addText(rotulo.toUpperCase(), { x: x + 0.15, y: y + 0.12, w: w - 0.3, h: 0.3,
    fontSize: 10, fontFace: BFONT, color: NEUTRO, charSpacing: 2, margin: 0 });
  s.addText(valor, { x: x + 0.15, y: y + 0.38, w: w - 0.3, h: 0.62,
    fontSize: 30, fontFace: HFONT, bold: true, color: corValor, margin: 0 });
  if (sub) s.addText(sub, { x: x + 0.15, y: y + h - 0.42, w: w - 0.3, h: 0.34,
    fontSize: 10.5, fontFace: BFONT, color: NEUTRO, margin: 0 });
}

// ---------- SLIDE 1 · CAPA (escura) ----------
let s = p.addSlide();
s.background = { color: TINTA };
s.addText("CONTROLFISC", { x: 0.7, y: 0.7, w: 8, h: 0.4, fontSize: 13,
  fontFace: BFONT, color: AMBAR, charSpacing: 5, bold: true });
s.addText("Inteligência de Dados para a\nTransição Tributária", { x: 0.7, y: 1.6, w: 8.6, h: 2.0,
  fontSize: 40, fontFace: HFONT, bold: true, color: PAPEL, lineSpacing: 46 });
s.addText("Auditoria da base, reparametrização do cadastro fiscal e monitoramento para o novo IVA Dual (IBS/CBS)",
  { x: 0.7, y: 3.7, w: 7.5, h: 0.6, fontSize: 16, fontFace: BFONT, color: "C9CCD3" });
s.addShape(p.shapes.LINE, { x: 0.7, y: 4.6, w: 2.2, h: 0, line: { color: AMBAR, width: 3 } });
s.addText("Apresentação institucional · 2026", { x: 0.7, y: 4.8, w: 5, h: 0.3,
  fontSize: 11, fontFace: BFONT, color: NEUTRO });

// ---------- SLIDE 2 · O PRAZO ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("O relógio regulatório já está correndo", { x: 0.5, y: 0.45, w: 9, h: 0.7,
  fontSize: 30, fontFace: HFONT, bold: true, color: TINTA });
celula(s, 0.5, 1.45, 4.4, 1.55, "Rejeição de notas fiscais", "03/08/2026",
  "documentos sem campos IBS/CBS deixam de ser aceitos (regime regular)", CRITICO);
celula(s, 5.1, 1.45, 4.4, 1.55, "Cruzamentos eletrônicos", "2027",
  "tudo que foi transmitido errado em 2026 fica armazenado e auditável", TINTA);
s.addShape(p.shapes.RECTANGLE, { x: 0.5, y: 3.35, w: 9.0, h: 1.35, fill: { color: TINTA } });
s.addText([
  { text: "Nota rejeitada = faturamento travado.  ", options: { color: PAPEL, bold: true } },
  { text: "O erro de parametrização de hoje é a autuação de amanhã, com data e hora registradas.",
    options: { color: "C9CCD3" } },
], { x: 0.85, y: 3.55, w: 8.3, h: 0.95, fontSize: 16, fontFace: BFONT, valign: "middle" });
rodape(s, 2);

// ---------- SLIDE 3 · PROBLEMA DE DADOS ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("O gargalo não é jurídico. É de dados.", { x: 0.5, y: 0.45, w: 9, h: 0.7,
  fontSize: 30, fontFace: HFONT, bold: true, color: TINTA });
s.addText("A tese tributária das grandes consultorias está pronta. O que trava a adequação é o que ninguém consegue fazer manualmente:",
  { x: 0.5, y: 1.25, w: 9, h: 0.6, fontSize: 15, fontFace: BFONT, color: TINTA });
const dores = [
  ["Cadastros gigantes", "30, 50, 100 mil itens com NCM genérico, cClassTrib vazio e CST inconsistente"],
  ["ERPs mal parametrizados", "o que o sistema diz é diferente do que sai na nota fiscal"],
  ["Amostra não resolve", "o item errado que fatura R$ 2 milhões/ano nunca está na amostra"],
];
dores.forEach((d, i) => {
  const x = 0.5 + i * 3.1;
  s.addShape(p.shapes.RECTANGLE, { x, y: 2.15, w: 2.9, h: 2.35, fill: { color: BRANCO },
    line: { color: TINTA, width: 1.5 } });
  s.addText(String(i + 1).padStart(2, "0"), { x: x + 0.2, y: 2.35, w: 1, h: 0.5,
    fontSize: 22, fontFace: HFONT, bold: true, color: CRITICO, margin: 0 });
  s.addText(d[0], { x: x + 0.2, y: 2.85, w: 2.5, h: 0.5, fontSize: 15.5,
    fontFace: BFONT, bold: true, color: TINTA, margin: 0 });
  s.addText(d[1], { x: x + 0.2, y: 3.35, w: 2.5, h: 1.0, fontSize: 12,
    fontFace: BFONT, color: NEUTRO, margin: 0 });
});
rodape(s, 3);

// ---------- SLIDE 4 · CASO DEMONSTRATIVO ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("O que encontramos quando auditamos 100% da base",
  { x: 0.5, y: 0.45, w: 9, h: 0.7, fontSize: 28, fontFace: HFONT, bold: true, color: TINTA });
s.addText("Caso demonstrativo · 120 documentos fiscais · emissão jan–jun/2026",
  { x: 0.5, y: 1.15, w: 9, h: 0.35, fontSize: 12, fontFace: BFONT, color: NEUTRO });
celula(s, 0.5, 1.65, 2.9, 1.5, "Notas em risco", "62,5%", "75 de 120 documentos", CRITICO);
celula(s, 3.55, 1.65, 2.9, 1.5, "Faturamento exposto", "R$ 1,0 mi", "41,2% do total emitido", CRITICO);
celula(s, 6.6, 1.65, 2.9, 1.5, "Tempo de auditoria", "segundos", "120 mil notas: minutos", OK);
s.addChart(p.charts.BAR, [{
  name: "Notas com achado",
  labels: ["Bloco IBS/CBS ausente", "cClassTrib ausente", "Alíquota divergente", "CST × CFOP", "NCM inválido"],
  values: [29, 20, 10, 9, 7],
}], {
  x: 0.5, y: 3.35, w: 9.0, h: 1.75, barDir: "bar",
  chartColors: [CRITICO], showLegend: false, showValue: true,
  dataLabelPosition: "outEnd", dataLabelColor: TINTA, dataLabelFontSize: 10,
  catAxisLabelColor: TINTA, catAxisLabelFontSize: 10.5, valAxisHidden: true,
  valGridLine: { style: "none" }, catGridLine: { style: "none" },
  chartArea: { fill: { color: PAPEL } },
});
rodape(s, 4);

// ---------- SLIDE 5 · METODOLOGIA ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("Metodologia em 3 fases", { x: 0.5, y: 0.45, w: 9, h: 0.7,
  fontSize: 30, fontFace: HFONT, bold: true, color: TINTA });
const fases = [
  ["FASE 1", "Diagnóstico", "30 dias", "Auditoria automatizada de 100% dos documentos e do cadastro do ERP. Entrega: exposição financeira quantificada."],
  ["FASE 2", "Reparametrização do cadastro", "60–90 dias", "O erro é corrigido na origem, no cadastro do ERP, e deixa de se reproduzir. Trilha de auditoria e homologação por tributarista."],
  ["FASE 3", "Monitoramento", "contínuo", "Auditoria mensal das emissões + simulador do impacto do split payment no capital de giro."],
];
fases.forEach((f, i) => {
  const x = 0.5 + i * 3.1;
  const destaque = i === 0;
  s.addShape(p.shapes.RECTANGLE, { x, y: 1.5, w: 2.9, h: 3.2,
    fill: { color: destaque ? TINTA : BRANCO }, line: { color: TINTA, width: 1.5 } });
  s.addText(f[0], { x: x + 0.2, y: 1.7, w: 2.5, h: 0.3, fontSize: 11, fontFace: BFONT,
    charSpacing: 3, bold: true, color: destaque ? AMBAR : NEUTRO, margin: 0 });
  s.addText(f[1], { x: x + 0.2, y: 2.0, w: 2.5, h: 0.5, fontSize: 21, fontFace: HFONT,
    bold: true, color: destaque ? PAPEL : TINTA, margin: 0 });
  s.addText(f[2], { x: x + 0.2, y: 2.5, w: 2.5, h: 0.35, fontSize: 12, fontFace: BFONT,
    italic: true, color: destaque ? "C9CCD3" : CRITICO, margin: 0 });
  s.addText(f[3], { x: x + 0.2, y: 2.95, w: 2.5, h: 1.6, fontSize: 11.5, fontFace: BFONT,
    color: destaque ? "C9CCD3" : TINTA, margin: 0 });
});
s.addText("A porta de entrada é o Diagnóstico: em 30 dias, um número que a diretoria entende.",
  { x: 0.5, y: 4.85, w: 9, h: 0.35, fontSize: 13, fontFace: BFONT, italic: true, color: NEUTRO });
rodape(s, 5);

// ---------- SLIDE 6 · ANTES/DEPOIS ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("Prova de valor: o antes e depois, medido sobre 100% da base",
  { x: 0.5, y: 0.45, w: 9, h: 0.7, fontSize: 28, fontFace: HFONT, bold: true, color: TINTA });
s.addChart(p.charts.BAR, [
  { name: "Antes", labels: ["R01 IBS/CBS", "R02 cClassTrib", "R05 Alíquota", "R04 CST×CFOP", "R03 NCM"],
    values: [29, 20, 10, 9, 7] },
  { name: "Depois", labels: ["R01 IBS/CBS", "R02 cClassTrib", "R05 Alíquota", "R04 CST×CFOP", "R03 NCM"],
    values: [0, 0, 0, 0, 0] },
], {
  x: 0.5, y: 1.35, w: 5.6, h: 3.3, barDir: "col",
  chartColors: [CRITICO, OK], showLegend: true, legendPos: "b", legendFontSize: 11,
  showValue: true, dataLabelPosition: "outEnd", dataLabelColor: TINTA, dataLabelFontSize: 10,
  catAxisLabelColor: TINTA, catAxisLabelFontSize: 9.5,
  valAxisLabelColor: NEUTRO, valGridLine: { color: LINHA, size: 0.5 },
  catGridLine: { style: "none" }, chartArea: { fill: { color: PAPEL } },
});
celula(s, 6.4, 1.45, 3.1, 1.45, "Conformidade final", "100%", "critério contratual: ≥ 98%", OK);
celula(s, 6.4, 3.1, 3.1, 1.45, "Rastreabilidade", "75/75", "correções na trilha de auditoria", TINTA);
rodape(s, 6);

// ---------- SLIDE 7 · SPLIT PAYMENT ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("2027: o imposto some do seu fluxo de caixa",
  { x: 0.5, y: 0.45, w: 9, h: 0.7, fontSize: 28, fontFace: HFONT, bold: true, color: TINTA });
s.addText("Com o split payment, o tributo é separado no momento do pagamento e transferido direto ao fisco. O dinheiro que hoje circula ~30 dias no caixa simplesmente não entra.",
  { x: 0.5, y: 1.2, w: 9, h: 0.7, fontSize: 14.5, fontFace: BFONT, color: TINTA });
celula(s, 0.5, 2.15, 4.4, 1.6, "Retido na fonte / mês", "R$ 107 mil",
  "projeção do caso demonstrativo (IVA 26,5%)", CRITICO);
celula(s, 5.1, 2.15, 4.4, 1.6, "Capital de giro a repor", "R$ 107 mil",
  "equivale a perder um mês de folga de caixa", TINTA);
s.addShape(p.shapes.RECTANGLE, { x: 0.5, y: 4.05, w: 9.0, h: 0.85, fill: { color: TINTA } });
s.addText("Quem não simular esse impacto em 2026 vai descobri-lo na prática em 2027.",
  { x: 0.85, y: 4.05, w: 8.3, h: 0.85, fontSize: 15, fontFace: BFONT, bold: true,
    color: AMBAR, valign: "middle" });
rodape(s, 7);

// ---------- SLIDE 8 · SEGURANÇA E GOVERNANÇA ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("Segurança e governança de dados", { x: 0.5, y: 0.45, w: 9, h: 0.7,
  fontSize: 30, fontFace: HFONT, bold: true, color: TINTA });
const seg = [
  ["Processamento 100% local", "os XMLs nunca saem do ambiente acordado com o cliente; nenhum dado trafega para nuvens de terceiros"],
  ["LGPD por desenho", "NDA antes de qualquer acesso; papel de operador de dados; eliminação ao término do projeto"],
  ["Trilha de auditoria completa", "toda alteração registrada campo a campo (antes/depois), pronta para fiscalização"],
  ["Dupla assinatura", "engenharia de dados (ControlFisc) + homologação jurídico-tributária (parceiro habilitado)"],
];
seg.forEach((d, i) => {
  const col = i % 2, lin = Math.floor(i / 2);
  const x = 0.5 + col * 4.6, y = 1.5 + lin * 1.7;
  s.addShape(p.shapes.RECTANGLE, { x, y, w: 4.4, h: 1.5, fill: { color: BRANCO },
    line: { color: TINTA, width: 1.5 } });
  s.addText(d[0], { x: x + 0.2, y: y + 0.15, w: 4.0, h: 0.4, fontSize: 14.5,
    fontFace: BFONT, bold: true, color: TINTA, margin: 0 });
  s.addText(d[1], { x: x + 0.2, y: y + 0.55, w: 4.0, h: 0.85, fontSize: 11.5,
    fontFace: BFONT, color: NEUTRO, margin: 0 });
});
rodape(s, 8);

// ---------- SLIDE 9 · MODELO DE TRABALHO ----------
s = p.addSlide();
s.background = { color: PAPEL };
s.addText("Como trabalhamos com grandes empresas", { x: 0.5, y: 0.45, w: 9, h: 0.7,
  fontSize: 28, fontFace: HFONT, bold: true, color: TINTA });
const passos = [
  ["1 · NDA e kickoff", "confidencialidade assinada; alinhamento com fiscal, contábil e TI"],
  ["2 · Diagnóstico em 30 dias", "auditoria de 100% da base; relatório executivo para a diretoria"],
  ["3 · Decisão com número na mesa", "a empresa decide a reparametrização sabendo exatamente o que está em jogo"],
  ["4 · Execução e homologação", "correção em massa + validação do tributarista + aceite ≥ 98%"],
];
passos.forEach((d, i) => {
  const y = 1.45 + i * 0.92;
  s.addShape(p.shapes.OVAL, { x: 0.5, y: y + 0.06, w: 0.62, h: 0.62,
    fill: { color: i === 1 ? CRITICO : TINTA } });
  s.addText(String(i + 1), { x: 0.5, y: y + 0.06, w: 0.62, h: 0.62, fontSize: 18,
    fontFace: HFONT, bold: true, color: PAPEL, align: "center", valign: "middle", margin: 0 });
  s.addText([
    { text: d[0] + "   ", options: { bold: true, color: TINTA } },
    { text: d[1], options: { color: NEUTRO } },
  ], { x: 1.35, y: y, w: 8.1, h: 0.75, fontSize: 14.5, fontFace: BFONT, valign: "middle", margin: 0 });
});
rodape(s, 9);

// ---------- SLIDE 10 · FECHAMENTO (escuro) ----------
s = p.addSlide();
s.background = { color: TINTA };
s.addText("Em 30 dias, você sabe exatamente\no tamanho da sua exposição.",
  { x: 0.7, y: 1.15, w: 8.6, h: 1.6, fontSize: 34, fontFace: HFONT, bold: true,
    color: PAPEL, lineSpacing: 42 });
s.addText("Antes que a Receita saiba.", { x: 0.7, y: 2.85, w: 8, h: 0.6,
  fontSize: 22, fontFace: HFONT, italic: true, color: AMBAR });
s.addShape(p.shapes.LINE, { x: 0.7, y: 3.75, w: 2.2, h: 0, line: { color: AMBAR, width: 3 } });
s.addText([
  { text: "CONTROLFISC", options: { bold: true, color: PAPEL, breakLine: true } },
  { text: "Business Intelligence · Engenharia de Dados · IA", options: { color: "C9CCD3", breakLine: true } },
  { text: "[e-mail]  ·  [telefone]  ·  [LinkedIn]", options: { color: NEUTRO } },
], { x: 0.7, y: 3.95, w: 8, h: 1.1, fontSize: 13, fontFace: BFONT, lineSpacing: 20 });

p.writeFile({ fileName: "../Documentos/10_Apresentacao_Institucional.pptx" })
  .then(() => console.log("PPTX gerado"));
