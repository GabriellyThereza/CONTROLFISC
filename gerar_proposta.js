const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  HeadingLevel, AlignmentType, WidthType, BorderStyle, ShadingType,
  LevelFormat, PageBreak, TabStopType,
} = require("docx");
const fs = require("fs");

const TINTA = "14181F", CRITICO = "C43B2E", NEUTRO = "8A8F98", CINZA_CLARO = "F2F1EC";

const semBorda = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const bordaFina = { style: BorderStyle.SINGLE, size: 6, color: TINTA };

function h1(t) {
  return new Paragraph({ heading: HeadingLevel.HEADING_1, spacing: { before: 360, after: 160 },
    children: [new TextRun({ text: t, bold: true, color: TINTA, font: "Cambria", size: 32 })] });
}
function h2(t) {
  return new Paragraph({ heading: HeadingLevel.HEADING_2, spacing: { before: 280, after: 120 },
    children: [new TextRun({ text: t, bold: true, color: CRITICO, font: "Cambria", size: 26 })] });
}
function p(runs, opts = {}) {
  if (typeof runs === "string") runs = [new TextRun({ text: runs, font: "Calibri", size: 22 })];
  return new Paragraph({ spacing: { after: 120, line: 300 }, ...opts, children: runs });
}
function b(t) { return new TextRun({ text: t, bold: true, font: "Calibri", size: 22 }); }
function r(t) { return new TextRun({ text: t, font: "Calibri", size: 22 }); }
function campo(t) { return new TextRun({ text: t, font: "Calibri", size: 22, highlight: "yellow" }); }
function bullet(runs) {
  if (typeof runs === "string") runs = [r(runs)];
  return new Paragraph({ numbering: { reference: "lista", level: 0 },
    spacing: { after: 80, line: 300 }, children: runs });
}

function cel(texto, opts = {}) {
  return new TableCell({
    width: { size: opts.w || 2340, type: WidthType.DXA },
    shading: opts.head ? { type: ShadingType.CLEAR, fill: TINTA } :
      (opts.zebra ? { type: ShadingType.CLEAR, fill: CINZA_CLARO } : undefined),
    margins: { top: 100, bottom: 100, left: 120, right: 120 },
    children: [new Paragraph({
      children: [new TextRun({ text: texto, font: "Calibri", size: 20,
        bold: !!opts.head || !!opts.bold, color: opts.head ? "FFFFFF" : TINTA })],
    })],
  });
}

function tabela(linhas, colW) {
  const rows = linhas.map((lin, i) => new TableRow({
    children: lin.map((c, j) => cel(c, { head: i === 0, zebra: i % 2 === 0 && i > 0, w: colW[j] })),
  }));
  return new Table({ columnWidths: colW, width: { size: colW.reduce((a, x) => a + x), type: WidthType.DXA }, rows });
}

const doc = new Document({
  numbering: { config: [{ reference: "lista",
    levels: [{ level: 0, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 360, hanging: 200 } } } }] }] },
  styles: { default: { document: { run: { font: "Calibri", size: 22 } } } },
  sections: [{
    properties: { page: { margin: { top: 1080, bottom: 1080, left: 1260, right: 1260 } } },
    children: [
      // CAPA
      new Paragraph({ spacing: { before: 2400, after: 60 }, children: [
        new TextRun({ text: "CONTROLFISC", bold: true, color: CRITICO,
          font: "Calibri", size: 22, characterSpacing: 60 })] }),
      new Paragraph({ spacing: { after: 160 }, children: [
        new TextRun({ text: "Proposta Comercial", bold: true, color: TINTA, font: "Cambria", size: 56 })] }),
      new Paragraph({ spacing: { after: 2000 }, children: [
        new TextRun({ text: "Adequação da Base de Dados Fiscais à Reforma Tributária (IBS/CBS)",
          color: NEUTRO, font: "Cambria", size: 28, italics: true })] }),
      p([b("Cliente: "), campo("[Razão social do cliente]")]),
      p([b("CNPJ: "), campo("[00.000.000/0001-00]")]),
      p([b("A/C: "), campo("[Nome · cargo]")]),
      p([b("Proposta nº: "), campo("[AAAA-NNN]"), r("      "), b("Data: "), campo("[dd/mm/aaaa]"),
        r("      "), b("Validade: "), r("30 dias")]),
      new Paragraph({ children: [new PageBreak()] }),

      // 1. CONTEXTO
      h1("1. Contexto e objetivo"),
      p([r("Desde 1º de janeiro de 2026, a fase de transição da Reforma Tributária exige a emissão de documentos fiscais eletrônicos com os campos dos novos tributos (IBS/CBS). A partir de "),
        b("03/08/2026"), r(", documentos sem esses campos passam a ser rejeitados para empresas do regime regular, e os dados transmitidos em 2026 ficam sujeitos a cruzamentos eletrônicos a partir de 2027.")]),
      p([r("Esta proposta tem por objetivo "), b("auditar, quantificar e corrigir a base de dados fiscais da Contratante"),
        r(", assegurando conformidade de emissão e preparando a empresa para o novo regime, com rastreabilidade integral de cada correção.")]),

      // 2. ESCOPO
      h1("2. Escopo dos serviços"),
      h2("Fase 1 · Diagnóstico Fiscal de Dados (30 dias)"),
      bullet("Auditoria automatizada de 100% dos documentos fiscais eletrônicos emitidos nos últimos 6 meses;"),
      bullet("Cruzamento entre o cadastro de produtos/serviços do ERP e os documentos emitidos (NCM, CST, cClassTrib, CFOP, campos IBS/CBS);"),
      bullet("Relatório executivo com a exposição financeira quantificada e plano de correção priorizado;"),
      bullet("Dashboard de risco entregue à Contratante e reunião de apresentação à diretoria."),
      h2("Fase 2 · Reparametrização do Cadastro Fiscal (60–90 dias)"),
      bullet("Construção das tabelas de-para (cProd → NCM e NCM → cClassTrib), item a item, a partir do cadastro da Contratante;"),
      bullet("Reparametrização do cadastro de itens no ERP, corrigindo o erro na origem, de modo que ele deixe de se reproduzir a cada nova emissão;"),
      bullet("Saneamento da base histórica em cópia, com trilha de auditoria campo a campo (motivo, fundamento, valor anterior, valor corrigido, data/hora, responsável pela homologação);"),
      bullet("Homologação de todas as correções, por classe, por profissional tributarista habilitado, identificado nominalmente neste contrato;"),
      bullet("Testes de emissão em ambiente de homologação dos autorizadores e manual de parametrização para a equipe fiscal da Contratante;"),
      bullet([b("Critério de aceite: "), r("mínimo de 98% da base sem achados críticos em nova rodada de auditoria e cadastro de itens ativos sem achados críticos.")]),
      bullet([b("Observação: "), r("documentos fiscais já autorizados não são alterados nem retransmitidos. A base histórica saneada constitui evidência técnica e insumo de simulação, não substituição dos documentos transmitidos.")]),
      h2("Fase 3 · Monitoramento Contínuo (mensal)"),
      bullet("Auditoria mensal das novas emissões com relatório de conformidade;"),
      bullet("Simulador do impacto do split payment no fluxo de caixa e capital de giro (projeção 2027);"),
      bullet("Alertas de mudanças regulatórias (regulamentos IBS/CBS e notas técnicas) com análise de impacto."),

      // 3. FORA DO ESCOPO
      h1("3. Itens fora do escopo"),
      bullet("Consultoria jurídico-tributária autônoma (a homologação é prestada por profissional habilitado parceiro);"),
      bullet("Customizações no ERP da Contratante (as correções são aplicadas nos dados; ajustes de sistema são executados pela equipe/fornecedor do ERP com nosso apoio técnico);"),
      bullet("Contencioso administrativo ou judicial."),

      // 4. INVESTIMENTO
      h1("4. Investimento"),
      tabela([
        ["Fase", "Prazo", "Investimento", "Faturamento"],
        ["1 · Diagnóstico", "30 dias", "[R$ 00.000]", "40% assinatura · 60% entrega"],
        ["2 · Reparametrização do cadastro", "60–90 dias", "[R$ 00.000]", "40% · 40% parcial · 20% aceite"],
        ["3 · Monitoramento", "mensal", "[R$ 0.000/mês]", "mensal · fidelidade 6 meses"],
      ], [2600, 1700, 2300, 3000]),
      p([r(""), new TextRun({ text: "Valores não incluem tributos incidentes sobre o faturamento, destacados em nota fiscal. Despesas de deslocamento, quando aplicáveis, serão previamente aprovadas pela Contratante.",
        font: "Calibri", size: 18, color: NEUTRO, italics: true })], { spacing: { before: 120, after: 200 } }),

      // 5. SEGURANÇA
      h1("5. Segurança da informação e LGPD"),
      bullet("Assinatura de termo de confidencialidade (NDA) previamente a qualquer acesso a dados;"),
      bullet("Processamento realizado em ambiente acordado com a Contratante, nenhum dado é transferido a nuvens ou terceiros não autorizados;"),
      bullet("Atuação como operadora de dados nos termos da LGPD (Lei 13.709/2018), com eliminação dos dados em até 30 dias após o encerramento, salvo obrigação legal de guarda;"),
      bullet("Trilha de auditoria integral de todas as alterações, disponibilizada à Contratante."),

      // 6. RESPONSABILIDADES
      h1("6. Papéis e responsabilidades"),
      tabela([
        ["Responsabilidade", "ControlFisc", "Parceiro tributário", "Contratante"],
        ["Extração, auditoria e correção de dados", "●", "", ""],
        ["Homologação jurídico-tributária", "", "●", ""],
        ["Fornecimento de dados e acessos", "", "", "●"],
        ["Dashboards e relatórios", "●", "", ""],
        ["Aprovação de entregas (aceite)", "", "", "●"],
      ], [4200, 1500, 2200, 1700]),

      // 7. CONDIÇÕES
      h1("7. Condições gerais"),
      bullet("Cronograma inicia após assinatura do contrato e disponibilização dos dados pela Contratante; atrasos na disponibilização suspendem o cronograma sem suspender os pagamentos programados;"),
      bullet("Scripts, metodologia e ferramentas permanecem de titularidade da ControlFisc; relatórios e a base corrigida são de titularidade da Contratante;"),
      bullet("Proposta válida por 30 dias a contar da data de emissão."),

      new Paragraph({ spacing: { before: 600, after: 400 }, children: [r("")] }),
      p([b("De acordo:")]),
      new Paragraph({ spacing: { before: 500 }, children: [
        new TextRun({ text: "_____________________________________", font: "Calibri", size: 22 })] }),
      p([campo("[Seu nome completo]"), r("  ·  Sócio-administrador  ·  ControlFisc")]),
      new Paragraph({ spacing: { before: 400 }, children: [
        new TextRun({ text: "_____________________________________", font: "Calibri", size: 22 })] }),
      p([campo("[Nome do representante]"), r("  ·  "), campo("[Razão social do cliente]")]),
    ],
  }],
});

Packer.toBuffer(doc).then(buf => {
  fs.writeFileSync("../Documentos/11_Modelo_Proposta_Comercial.docx", buf);
  console.log("DOCX gerado");
});
