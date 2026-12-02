"""
PLANILHA · ControlFisc (v3)
====================================
Gerador de XLSX usando apenas a biblioteca padrão (zipfile + XML).
Mantém a ADR-002 (zero dependências).

Layout v3, padrão de entregável corporativo:
  - Coluna e linha de respiro (nada colado na borda da planilha)
  - Indicadores em cartões lado a lado, com moldura
  - Hierarquia de cor com propósito: vermelho só para exposição financeira,
    âmbar para pendência de ação, tinta para números neutros
  - Cabeçalho de tabela em faixa escura, zebra, totais com regra superior
  - Congelamento, autofiltro, gridlines ocultas e setup de impressão

Uso:
    from planilha import escrever_trilha
    escrever_trilha("trilha.xlsx", trilha, cliente="Distribuidora Alfa Ltda")
"""
import zipfile
from datetime import datetime
from xml.sax.saxutils import escape

# --------------------------------------------------------------- paleta
TINTA = "FF14181F"
PAPEL = "FFF7F6F2"
CARTAO = "FFF7F6F2"
ZEBRA = "FFF7F6F2"
CRITICO = "FFC43B2E"
AMBAR_TXT = "FF8A5A00"
AMBAR_BG = "FFFDF3D8"
MEDIO = "FF8A8F98"
LINHA = "FFD8D5CC"

DESCRICAO_REGRA = {
    "R00": "XML malformado ou estrutura inválida",
    "R01": "Bloco IBS/CBS ausente",
    "R02": "cClassTrib ausente",
    "R03": "NCM genérico ou inválido",
    "R04": "CST inconsistente com CFOP",
    "R05": "Valores IBS/CBS divergentes",
}
SEVERIDADE = {"R00": "Crítico", "R01": "Crítico", "R02": "Crítico",
              "R03": "Alto", "R04": "Médio", "R05": "Alto"}

# Índices de cellXfs (ordem exata do bloco <cellXfs>)
S_VAZIO = 0
S_TITULO = 1
S_SUBTITULO = 2
S_CARD_ROTULO = 3
S_CARD_NUM = 4
S_CARD_MOEDA = 5
S_CARD_ALERTA = 6
S_CARD_NOTA = 7
S_HEADER = 8
S_HEADER_NUM = 9
S_TEXTO = 10
S_TEXTO_Z = 11
S_MOEDA = 12
S_MOEDA_Z = 13
S_PCT = 14
S_PCT_Z = 15
S_NUM = 16
S_NUM_Z = 17
S_CODIGO = 18
S_CODIGO_Z = 19
S_TOTAL_TXT = 20
S_TOTAL_NUM = 21
S_TOTAL_MOEDA = 22
S_TOTAL_PCT = 23
S_RODAPE = 24
S_DATA = 25
S_DATA_Z = 26
S_STATUS = 27
S_TEXTO_WRAP = 28

_STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="3">
  <numFmt numFmtId="164" formatCode="&quot;R$&quot;\\ #,##0.00"/>
  <numFmt numFmtId="165" formatCode="dd/mm/yyyy\\ hh:mm"/>
  <numFmt numFmtId="166" formatCode="0.0%"/>
</numFmts>
<fonts count="11">
  <font><sz val="10"/><name val="Arial"/><color rgb="{TINTA}"/></font>
  <font><b/><sz val="16"/><color rgb="{TINTA}"/><name val="Arial"/></font>
  <font><sz val="9"/><color rgb="{MEDIO}"/><name val="Arial"/></font>
  <font><b/><sz val="8"/><color rgb="{MEDIO}"/><name val="Arial"/></font>
  <font><b/><sz val="15"/><color rgb="{TINTA}"/><name val="Arial"/></font>
  <font><b/><sz val="15"/><color rgb="{CRITICO}"/><name val="Arial"/></font>
  <font><b/><sz val="15"/><color rgb="{AMBAR_TXT}"/><name val="Arial"/></font>
  <font><b/><sz val="9"/><color rgb="{PAPEL}"/><name val="Arial"/></font>
  <font><b/><sz val="10"/><color rgb="{TINTA}"/><name val="Arial"/></font>
  <font><sz val="9"/><color rgb="{MEDIO}"/><name val="Arial"/></font>
  <font><b/><sz val="9"/><color rgb="{AMBAR_TXT}"/><name val="Arial"/></font>
</fonts>
<fills count="5">
  <fill><patternFill patternType="none"/></fill>
  <fill><patternFill patternType="gray125"/></fill>
  <fill><patternFill patternType="solid"><fgColor rgb="{TINTA}"/><bgColor indexed="64"/></patternFill></fill>
  <fill><patternFill patternType="solid"><fgColor rgb="{CARTAO}"/><bgColor indexed="64"/></patternFill></fill>
  <fill><patternFill patternType="solid"><fgColor rgb="{AMBAR_BG}"/><bgColor indexed="64"/></patternFill></fill>
</fills>
<borders count="6">
  <border><left/><right/><top/><bottom/><diagonal/></border>
  <border><left style="thin"><color rgb="{LINHA}"/></left><right style="thin"><color rgb="{LINHA}"/></right>
    <top style="thin"><color rgb="{LINHA}"/></top><bottom/><diagonal/></border>
  <border><left style="thin"><color rgb="{LINHA}"/></left><right style="thin"><color rgb="{LINHA}"/></right>
    <top/><bottom style="thin"><color rgb="{LINHA}"/></bottom><diagonal/></border>
  <border><left/><right/><top/><bottom style="thin"><color rgb="{LINHA}"/></bottom><diagonal/></border>
  <border><left/><right/><top style="medium"><color rgb="{TINTA}"/></top><bottom/><diagonal/></border>
  <border><left/><right/><top/><bottom style="medium"><color rgb="{TINTA}"/></bottom><diagonal/></border>
</borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="29">
  <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
  <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"
      applyAlignment="1"><alignment vertical="center"/></xf>
  <xf numFmtId="0" fontId="2" fillId="0" borderId="5" xfId="0" applyFont="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center"/></xf>
  <xf numFmtId="0" fontId="3" fillId="3" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="4" fillId="3" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
  <xf numFmtId="164" fontId="5" fillId="3" borderId="2" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="6" fillId="3" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="3" fillId="3" borderId="2" xfId="0" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment horizontal="left" vertical="top" indent="1"/></xf>
  <xf numFmtId="0" fontId="7" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"
      applyAlignment="1"><alignment horizontal="left" vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="7" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"
      applyAlignment="1"><alignment horizontal="right" vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="0" fillId="0" borderId="3" xfId="0" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="0" fillId="3" borderId="3" xfId="0" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="164" fontId="0" fillId="0" borderId="3" xfId="0" applyNumberFormat="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="164" fontId="0" fillId="3" borderId="3" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="166" fontId="0" fillId="0" borderId="3" xfId="0" applyNumberFormat="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="166" fontId="0" fillId="3" borderId="3" xfId="0" applyNumberFormat="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="0" fillId="0" borderId="3" xfId="0" applyBorder="1"
      applyAlignment="1"><alignment horizontal="right" vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="0" fillId="3" borderId="3" xfId="0" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment horizontal="right" vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="8" fillId="0" borderId="3" xfId="0" applyFont="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="8" fillId="3" borderId="3" xfId="0" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="8" fillId="0" borderId="4" xfId="0" applyFont="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="8" fillId="0" borderId="4" xfId="0" applyFont="1" applyBorder="1"
      applyAlignment="1"><alignment horizontal="right" vertical="center" indent="1"/></xf>
  <xf numFmtId="164" fontId="8" fillId="0" borderId="4" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="166" fontId="8" fillId="0" borderId="4" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="9" fillId="0" borderId="0" xfId="0" applyFont="1"
      applyAlignment="1"><alignment vertical="center"/></xf>
  <xf numFmtId="165" fontId="9" fillId="0" borderId="3" xfId="0" applyNumberFormat="1" applyFont="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="165" fontId="9" fillId="3" borderId="3" xfId="0" applyNumberFormat="1" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="10" fillId="4" borderId="3" xfId="0" applyFont="1" applyFill="1" applyBorder="1"
      applyAlignment="1"><alignment vertical="center" indent="1"/></xf>
  <xf numFmtId="0" fontId="0" fillId="0" borderId="3" xfId="0" applyBorder="1"
      applyAlignment="1"><alignment vertical="top" wrapText="1" indent="1"/></xf>
</cellXfs>
</styleSheet>"""

_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""

_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

_WB_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>
<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

_WORKBOOK = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
<sheets>
  <sheet name="Resumo" sheetId="1" r:id="rId1"/>
  <sheet name="Trilha de Auditoria" sheetId="2" r:id="rId2"/>
  <sheet name="Metodologia" sheetId="3" r:id="rId3"/>
</sheets>
</workbook>"""

_IMPRESSAO = ('<pageMargins left="0.5" right="0.5" top="0.6" bottom="0.6" header="0.3" footer="0.3"/>'
              '<pageSetup orientation="landscape" fitToWidth="1" fitToHeight="0" paperSize="9"/>')


def _col(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _txt(ref, valor, estilo=S_TEXTO):
    v = escape(str(valor)) if valor is not None else ""
    return f'<c r="{ref}" s="{estilo}" t="inlineStr"><is><t xml:space="preserve">{v}</t></is></c>'


def _num(ref, valor, estilo=S_MOEDA):
    return f'<c r="{ref}" s="{estilo}"><v>{valor}</v></c>'


def _serial(iso):
    try:
        dt = datetime.fromisoformat(iso)
    except (ValueError, TypeError):
        return None
    d = dt - datetime(1899, 12, 30)
    return round(d.days + d.seconds / 86400.0, 6)


# ------------------------------------------------------------- aba Resumo
def _aba_resumo(trilha, cliente):
    total = len(trilha)
    valor = sum(float(t.get("valor_nf", 0) or 0) for t in trilha)
    notas = len({t["arquivo"] for t in trilha})
    pendentes = sum(1 for t in trilha if t["status"] == "PENDENTE_HOMOLOGACAO")

    por_regra, valor_regra = {}, {}
    for t in trilha:
        c = t["regra"]
        por_regra[c] = por_regra.get(c, 0) + 1
        valor_regra[c] = valor_regra.get(c, 0) + float(t.get("valor_nf", 0) or 0)

    merges, rows = [], []

    # Cabeçalho, B2 título, B3 subtítulo com regra inferior
    rows.append(f'<row r="2" ht="24" customHeight="1">{_txt("B2", "Trilha de Auditoria", S_TITULO)}</row>')
    merges.append("B2:H2")
    sub = f"{cliente} · ControlFisc · gerado em {datetime.now().strftime('%d/%m/%Y às %H:%M')}"
    linha3 = "".join(_txt(f"{_col(i)}3", sub if i == 2 else "", S_SUBTITULO) for i in range(2, 9))
    rows.append(f'<row r="3" ht="20" customHeight="1">{linha3}</row>')
    merges.append("B3:H3")

    # Cartões de indicadores, grade 2x2, pares de colunas de larguras iguais
    cards = [
        ("CORREÇÕES APLICADAS", total, S_CARD_NUM),
        ("NOTAS FISCAIS AFETADAS", notas, S_CARD_NUM),
        ("VALOR DAS NOTAS AFETADAS", round(valor, 2), S_CARD_MOEDA),
        ("PENDENTES DE HOMOLOGAÇÃO", pendentes, S_CARD_ALERTA),
    ]
    for idx in range(4):
        lin = 5 + (idx // 2) * 3
        c0, c1 = ("B", "C") if idx % 2 == 0 else ("D", "E")
        merges.append(f"{c0}{lin}:{c1}{lin}")
        merges.append(f"{c0}{lin+1}:{c1}{lin+1}")

    for par in (0, 1):
        lin = 5 + par * 3
        e, d = cards[par * 2], cards[par * 2 + 1]
        rot = (_txt(f"B{lin}", e[0], S_CARD_ROTULO) + _txt(f"C{lin}", "", S_CARD_ROTULO)
               + _txt(f"D{lin}", d[0], S_CARD_ROTULO) + _txt(f"E{lin}", "", S_CARD_ROTULO))
        rows.append(f'<row r="{lin}" ht="18" customHeight="1">{rot}</row>')
        val_ = (_num(f"B{lin+1}", e[1], e[2]) + _txt(f"C{lin+1}", "", e[2])
                + _num(f"D{lin+1}", d[1], d[2]) + _txt(f"E{lin+1}", "", d[2]))
        rows.append(f'<row r="{lin+1}" ht="28" customHeight="1">{val_}</row>')

    # Tabela por regra
    cab = 12
    heads = [("Regra", S_HEADER), ("Descrição do achado", S_HEADER), ("", S_HEADER),
             ("Severidade", S_HEADER), ("Correções", S_HEADER_NUM), ("% do total", S_HEADER_NUM),
             ("Valor das notas", S_HEADER_NUM)]
    cs = "".join(_txt(f"{_col(i+2)}{cab}", h[0], h[1]) for i, h in enumerate(heads))
    rows.append(f'<row r="{cab}" ht="20" customHeight="1">{cs}</row>')
    merges.append(f"C{cab}:D{cab}")

    r = cab + 1
    for cod in sorted(por_regra):
        n = por_regra[cod]
        pct = n / total if total else 0
        z = (r - cab) % 2 == 0
        cs = (_txt(f"B{r}", cod, S_CODIGO_Z if z else S_CODIGO)
              + _txt(f"C{r}", DESCRICAO_REGRA.get(cod, cod), S_TEXTO_Z if z else S_TEXTO)
              + _txt(f"D{r}", "", S_TEXTO_Z if z else S_TEXTO)
              + _txt(f"E{r}", SEVERIDADE.get(cod, "-"), S_TEXTO_Z if z else S_TEXTO)
              + _num(f"F{r}", n, S_NUM_Z if z else S_NUM)
              + _num(f"G{r}", round(pct, 4), S_PCT_Z if z else S_PCT)
              + _num(f"H{r}", round(valor_regra[cod], 2), S_MOEDA_Z if z else S_MOEDA))
        rows.append(f'<row r="{r}" ht="17" customHeight="1">{cs}</row>')
        merges.append(f"C{r}:D{r}")
        r += 1

    cs = (_txt(f"B{r}", "TOTAL", S_TOTAL_TXT) + _txt(f"C{r}", "", S_TOTAL_TXT)
          + _txt(f"D{r}", "", S_TOTAL_TXT) + _txt(f"E{r}", "", S_TOTAL_TXT)
          + _num(f"F{r}", total, S_TOTAL_NUM) + _num(f"G{r}", 1, S_TOTAL_PCT)
          + _num(f"H{r}", round(valor, 2), S_TOTAL_MOEDA))
    rows.append(f'<row r="{r}" ht="19" customHeight="1">{cs}</row>')

    n1 = r + 2
    rows.append(f'<row r="{n1}" ht="15" customHeight="1">{_txt(f"B{n1}", "O valor exibido é o total das notas fiscais em que houve correção, não é o valor do tributo em risco.", S_RODAPE)}</row>')
    merges.append(f"B{n1}:H{n1}")
    n2 = n1 + 1
    rows.append(f'<row r="{n2}" ht="15" customHeight="1">{_txt(f"B{n2}", "Toda correção permanece PENDENTE DE HOMOLOGAÇÃO até validação por profissional tributarista habilitado.", S_RODAPE)}</row>')
    merges.append(f"B{n2}:H{n2}")

    merges_xml = '<mergeCells count="%d">%s</mergeCells>' % (
        len(merges), "".join(f'<mergeCell ref="{m}"/>' for m in merges))

    cols = ('<col min="1" max="1" width="2.5" customWidth="1"/>'
            '<col min="2" max="2" width="18" customWidth="1"/>'
            '<col min="3" max="3" width="22" customWidth="1"/>'
            '<col min="4" max="4" width="18" customWidth="1"/>'
            '<col min="5" max="5" width="22" customWidth="1"/>'
            '<col min="6" max="6" width="13" customWidth="1"/>'
            '<col min="7" max="7" width="13" customWidth="1"/>'
            '<col min="8" max="8" width="19" customWidth="1"/>')

    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<sheetViews><sheetView workbookViewId="0" tabSelected="1" showGridLines="0"/></sheetViews>
<sheetFormatPr defaultRowHeight="15"/>
<cols>{cols}</cols>
<sheetData>{''.join(rows)}</sheetData>
{merges_xml}
{_IMPRESSAO}
</worksheet>"""


# ------------------------------------------------------------- aba Trilha
def _aba_trilha(trilha):
    heads = ["Data/Hora", "Arquivo", "Nº NF", "Valor da NF", "Regra", "Campo",
             "Valor anterior", "Valor corrigido", "Motivo da correção",
             "Fundamento / origem", "Status", "Homologado por"]
    larguras = [18, 16, 10, 18, 10, 15, 24, 28, 62, 56, 26, 20]
    cols = "".join(f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>'
                   for i, w in enumerate(larguras))

    num_cols = {3}  # "Valor da NF" alinhado à direita no cabeçalho
    cs = "".join(_txt(f"{_col(i+1)}1", h, S_HEADER_NUM if i in num_cols else S_HEADER)
                 for i, h in enumerate(heads))
    rows = [f'<row r="1" ht="22" customHeight="1">{cs}</row>']

    for i, t in enumerate(trilha, start=2):
        z = i % 2 == 0
        st = S_TEXTO_Z if z else S_TEXTO
        stm = S_MOEDA_Z if z else S_MOEDA
        std = S_DATA_Z if z else S_DATA
        sts = S_STATUS if t["status"] == "PENDENTE_HOMOLOGACAO" else st
        stc = S_CODIGO_Z if z else S_CODIGO

        s = _serial(t["timestamp"])
        c_data = _num(f"A{i}", s, std) if s is not None else _txt(f"A{i}", t["timestamp"], st)

        cs = (c_data
              + _txt(f"B{i}", t["arquivo"], st)
              + _txt(f"C{i}", t.get("numero_nf", ""), st)
              + _num(f"D{i}", round(float(t.get("valor_nf", 0) or 0), 2), stm)
              + _txt(f"E{i}", t["regra"], stc)
              + _txt(f"F{i}", t["campo"], st)
              + _txt(f"G{i}", t["valor_antes"], st)
              + _txt(f"H{i}", t["valor_depois"], st)
              + _txt(f"I{i}", t.get("motivo", ""), st)
              + _txt(f"J{i}", t.get("fundamento", ""), st)
              + _txt(f"K{i}", t["status"], sts)
              + _txt(f"L{i}", t["homologado_por"], st))
        rows.append(f'<row r="{i}" ht="16" customHeight="1">{cs}</row>')

    nlin = max(len(trilha) + 1, 2)
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<sheetViews><sheetView workbookViewId="0" showGridLines="0">
  <pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>
</sheetView></sheetViews>
<sheetFormatPr defaultRowHeight="15"/>
<cols>{cols}</cols>
<sheetData>{''.join(rows)}</sheetData>
<autoFilter ref="A1:L{nlin}"/>
{_IMPRESSAO}
</worksheet>"""


# ------------------------------------------------------- aba Metodologia
METODOLOGIA = [
    ("Como cada correção é aplicada", None),
    ("R01 · Bloco IBS/CBS ausente",
     "O documento foi emitido sem o grupo de tributação IBS/CBS. O grupo é inserido com base "
     "no valor do produto (vBC = vProd) e nas alíquotas de teste da fase de transição. "
     "Fundamento: NT 2025.002."),
    ("R02 · cClassTrib ausente",
     "O código de classificação tributária é preenchido a partir da tabela de-para NCM → cClassTrib, "
     "construída e homologada em conjunto com o cliente. Nenhum código é inferido pelo sistema."),
    ("R03 · NCM genérico ou inválido",
     "O NCM é substituído usando a tabela de-para cProd → NCM do cadastro homologado do cliente. "
     "Produtos sem correspondência na tabela NÃO são corrigidos automaticamente."),
    ("R04 · CST inconsistente com CFOP",
     "CST de isenção (40/41) combinado com CFOP de venda tributada indica erro de parametrização do ERP. "
     "A correção é sugerida, mas pode haver isenção legítima, homologação do tributarista é obrigatória."),
    ("R05 · Valores IBS/CBS divergentes",
     "Recálculo determinístico: vIBS = vProd × 0,1% e vCBS = vProd × 0,9% (alíquotas de teste da transição). "
     "Tolerância aplicada: R$ 0,05 por item."),
    ("", None),
    ("Limites e responsabilidades", None),
    ("Homologação obrigatória",
     "Toda correção nasce com status PENDENTE_HOMOLOGACAO. Nenhuma correção é definitiva sem validação "
     "de profissional tributarista habilitado, identificado nominalmente em contrato."),
    ("Documentos originais preservados",
     "As correções são gravadas em cópia. O diretório de documentos originais é imutável."),
    ("Alíquotas parametrizadas",
     "As alíquotas de teste (0,1% IBS / 0,9% CBS) são parâmetros de configuração. "
     "Mudanças regulatórias exigem nova versão das regras."),
    ("Escopo desta versão",
     "Auditoria e saneamento de NF-e modelo 55 (layout 4.00). NFS-e, CT-e e NFC-e não são cobertos nesta versão."),
]


def _aba_metodologia():
    rows, merges = [], []
    rows.append(f'<row r="2" ht="24" customHeight="1">{_txt("B2", "Metodologia do Saneamento", S_TITULO)}</row>')
    merges.append("B2:D2")
    sub = "ControlFisc · como cada correção foi feita e sob quais limites"
    l3 = "".join(_txt(f"{_col(i)}3", sub if i == 2 else "", S_SUBTITULO) for i in range(2, 5))
    rows.append(f'<row r="3" ht="20" customHeight="1">{l3}</row>')
    merges.append("B3:D3")

    r = 5
    for titulo, texto in METODOLOGIA:
        if texto is None:
            if titulo:
                cs = _txt(f"B{r}", titulo, S_HEADER) + _txt(f"C{r}", "", S_HEADER) + _txt(f"D{r}", "", S_HEADER)
                rows.append(f'<row r="{r}" ht="20" customHeight="1">{cs}</row>')
                merges.append(f"B{r}:D{r}")
            r += 1
            continue
        cs = (_txt(f"B{r}", titulo, S_CODIGO) + _txt(f"C{r}", texto, S_TEXTO_WRAP)
              + _txt(f"D{r}", "", S_TEXTO_WRAP))
        rows.append(f'<row r="{r}" ht="46" customHeight="1">{cs}</row>')
        merges.append(f"C{r}:D{r}")
        r += 1

    merges_xml = '<mergeCells count="%d">%s</mergeCells>' % (
        len(merges), "".join(f'<mergeCell ref="{m}"/>' for m in merges))
    cols = ('<col min="1" max="1" width="2.5" customWidth="1"/>'
            '<col min="2" max="2" width="34" customWidth="1"/>'
            '<col min="3" max="3" width="70" customWidth="1"/>'
            '<col min="4" max="4" width="40" customWidth="1"/>')
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<sheetViews><sheetView workbookViewId="0" showGridLines="0"/></sheetViews>
<sheetFormatPr defaultRowHeight="15"/>
<cols>{cols}</cols>
<sheetData>{''.join(rows)}</sheetData>
{merges_xml}
{_IMPRESSAO}
</worksheet>"""


def escrever_trilha(caminho, trilha, cliente=None, resumo=None):
    """Grava a trilha de auditoria em XLSX formatado, com aba de resumo executivo."""
    trilha = trilha or []
    cliente = cliente or "Base auditada"
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", _CONTENT_TYPES)
        z.writestr("_rels/.rels", _RELS)
        z.writestr("xl/workbook.xml", _WORKBOOK)
        z.writestr("xl/_rels/workbook.xml.rels", _WB_RELS)
        z.writestr("xl/styles.xml", _STYLES)
        z.writestr("xl/worksheets/sheet1.xml", _aba_resumo(trilha, cliente))
        z.writestr("xl/worksheets/sheet2.xml", _aba_trilha(trilha))
        z.writestr("xl/worksheets/sheet3.xml", _aba_metodologia())
    return caminho
