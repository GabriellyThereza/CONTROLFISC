"""Gera XMLs de NF-e fictícios (simplificados) para demonstração do auditor.
Simula uma base com problemas típicos: campos IBS/CBS ausentes, NCM genérico,
cClassTrib ausente, CST inconsistente.
"""
import random
import os

random.seed(42)

OUT = os.path.join(os.path.dirname(__file__), "..", "amostras_xml")
os.makedirs(OUT, exist_ok=True)

# NCM correto POR PRODUTO (espelha o cadastro do ERP)
NCM_POR_PRODUTO = {
    "P-1001": "84713012", "P-1002": "85176255", "P-1003": "39269090",
    "P-1004": "48202000", "P-1005": "73269090", "P-1006": "94036000",
}
NCM_GENERICO = "00000000"

TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<nfeProc versao="4.00" xmlns="http://www.portalfiscal.inf.br/nfe">
  <NFe>
    <infNFe Id="NFe{chave}" versao="4.00">
      <ide>
        <cUF>35</cUF><natOp>VENDA</natOp><mod>55</mod><serie>1</serie>
        <nNF>{nnf}</nNF><dhEmi>{data}</dhEmi><tpNF>1</tpNF><idDest>1</idDest>
      </ide>
      <emit>
        <CNPJ>12345678000199</CNPJ><xNome>DISTRIBUIDORA EXEMPLO LTDA</xNome>
        <CNAE>4649499</CNAE><CRT>3</CRT>
      </emit>
      <dest>
        <CNPJ>{dest_cnpj}</CNPJ><xNome>{dest_nome}</xNome>
      </dest>
      <det nItem="1">
        <prod>
          <cProd>{cprod}</cProd><xProd>{xprod}</xProd>
          <NCM>{ncm}</NCM><CFOP>{cfop}</CFOP>
          <qCom>{qtd}</qCom><vUnCom>{vun}</vUnCom><vProd>{vprod}</vProd>
        </prod>
        <imposto>
          <ICMS><ICMS00><orig>0</orig><CST>{cst}</CST></ICMS00></ICMS>
          {bloco_ibscbs}
        </imposto>
      </det>
      <total><ICMSTot><vNF>{vprod}</vNF></ICMSTot></total>
    </infNFe>
  </NFe>
</nfeProc>
"""

BLOCO_IBSCBS_OK = """<IBSCBS>
            <CST>{cst_ibs}</CST>
            <cClassTrib>{cclass}</cClassTrib>
            <gIBSCBS>
              <vBC>{vbc}</vBC>
              <gIBSUF><pIBSUF>0.10</pIBSUF><vIBSUF>{vibs}</vIBSUF></gIBSUF>
              <gCBS><pCBS>0.90</pCBS><vCBS>{vcbs}</vCBS></gCBS>
            </gIBSCBS>
          </IBSCBS>"""

BLOCO_SEM_CCLASS = """<IBSCBS>
            <CST>{cst_ibs}</CST>
            <gIBSCBS>
              <vBC>{vbc}</vBC>
              <gIBSUF><pIBSUF>0.10</pIBSUF><vIBSUF>{vibs}</vIBSUF></gIBSUF>
              <gCBS><pCBS>0.90</pCBS><vCBS>{vcbs}</vCBS></gCBS>
            </gIBSCBS>
          </IBSCBS>"""

PRODUTOS = [
    ("P-1001", "NOTEBOOK 15 POL 16GB"),
    ("P-1002", "ROTEADOR WIFI 6 DUAL BAND"),
    ("P-1003", "ORGANIZADOR PLASTICO 40L"),
    ("P-1004", "CADERNO CAPA DURA 200FL"),
    ("P-1005", "SUPORTE METALICO MONITOR"),
    ("P-1006", "MESA ESCRITORIO 1,40M"),
]

DESTS = [
    ("98765432000188", "COMERCIAL ALFA LTDA"),
    ("11222333000144", "BETA SUPRIMENTOS SA"),
    ("55666777000122", "GAMA LOGISTICA LTDA"),
]

n_total = 120
for i in range(n_total):
    cprod, xprod = random.choice(PRODUTOS)
    dest = random.choice(DESTS)
    vun = round(random.uniform(50, 4000), 2)
    qtd = random.randint(1, 20)
    vprod = round(vun * qtd, 2)
    vbc = vprod
    vibs = round(vbc * 0.001, 2)
    vcbs = round(vbc * 0.009, 2)

    # Distribuição de problemas na base (simulando ERP mal parametrizado)
    r = random.random()
    ncm = NCM_POR_PRODUTO[cprod]          # por padrão, o NCM correto do produto
    cst = "00"
    cfop = "5102"
    if r < 0.42:  # nota íntegra
        bloco = BLOCO_IBSCBS_OK.format(cst_ibs="000", cclass="000001", vbc=vbc, vibs=vibs, vcbs=vcbs)
    elif r < 0.64:  # sem bloco IBS/CBS (rejeição a partir de 03/08/2026)
        bloco = ""
    elif r < 0.80:  # sem cClassTrib
        bloco = BLOCO_SEM_CCLASS.format(cst_ibs="000", vbc=vbc, vibs=vibs, vcbs=vcbs)
    elif r < 0.86:  # NCM genérico/inválido (erro na emissão)
        ncm = NCM_GENERICO if random.random() < 0.7 else "1234"
        bloco = BLOCO_IBSCBS_OK.format(cst_ibs="000", cclass="000001", vbc=vbc, vibs=vibs, vcbs=vcbs)
    elif r < 0.92:  # valores IBS/CBS calculados com alíquota errada (ERP desatualizado)
        vcbs_errado = round(vbc * 0.02, 2)
        bloco = BLOCO_IBSCBS_OK.format(cst_ibs="000", cclass="000001", vbc=vbc, vibs=vibs, vcbs=vcbs_errado)
    else:  # CST ICMS x CFOP inconsistente
        cst = "40"  # isenta, mas CFOP de venda tributada
        bloco = BLOCO_IBSCBS_OK.format(cst_ibs="000", cclass="000001", vbc=vbc, vibs=vibs, vcbs=vcbs)

    xml = TEMPLATE.format(
        chave=f"3526{random.randint(10**39, 10**40-1)}"[:44],
        nnf=1000 + i,
        data=f"2026-0{random.randint(1,6)}-{random.randint(10,28)}T10:00:00-03:00",
        dest_cnpj=dest[0], dest_nome=dest[1],
        cprod=cprod, xprod=xprod, ncm=ncm, cfop=cfop,
        qtd=qtd, vun=vun, vprod=vprod, cst=cst,
        bloco_ibscbs=bloco,
    )
    with open(os.path.join(OUT, f"NFe_{1000+i}.xml"), "w", encoding="utf-8") as f:
        f.write(xml)

print(f"{n_total} XMLs de amostra gerados em {os.path.abspath(OUT)}")
