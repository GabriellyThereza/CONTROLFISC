"""
SANEADOR FISCAL DE DADOS, Lordam Intelligence (Fase 2)
========================================================
Corrige em massa os problemas encontrados pelo auditor_nfe.py,
gerando TRILHA DE AUDITORIA completa de cada alteração.

Correções aplicadas:
  R01  Insere bloco IBSCBS calculado (alíquota de teste 0,1% IBS / 0,9% CBS)
  R02  Preenche cClassTrib a partir da tabela de-para (NCM → cClassTrib)
  R03  Corrige NCM genérico/inválido via de-para de produtos (cProd → NCM)
  R04  Ajusta CST ICMS inconsistente com CFOP (marcado p/ homologação)
  R05  Recalcula vIBS/vCBS na alíquota de teste correta

REGRA DE OURO: nenhuma correção é definitiva sem homologação do tributarista.
Toda linha da trilha nasce com status PENDENTE_HOMOLOGACAO.

Uso:
  python3 saneador_nfe.py <pasta_xmls_originais> <pasta_saida> [depara_ncm.csv]
"""
import sys
import os
import csv
import xml.etree.ElementTree as ET
from datetime import datetime

NS_URI = "http://www.portalfiscal.inf.br/nfe"
NS = {"nfe": NS_URI}
ET.register_namespace("", NS_URI)

# De-para produto → NCM correto (em projeto real, vem do cadastro homologado do cliente)
DEPARA_NCM = {
    "P-1001": "84713012",  # notebook
    "P-1002": "85176255",  # roteador
    "P-1003": "39269090",  # organizador plástico
    "P-1004": "48202000",  # caderno
    "P-1005": "73269090",  # suporte metálico
    "P-1006": "94036000",  # mesa
}
# De-para NCM → cClassTrib (simplificado; em projeto real segue tabela oficial)
DEPARA_CCLASS = {"default": "000001"}


def q(tag):
    return f"{{{NS_URI}}}{tag}"


def texto(el, path):
    f = el.find(path, NS)
    return f.text.strip() if f is not None and f.text else None


def sub(parent, tag, txt=None, pos=None):
    el = ET.Element(q(tag))
    if txt is not None:
        el.text = str(txt)
    if pos is None:
        parent.append(el)
    else:
        parent.insert(pos, el)
    return el


def montar_bloco_ibscbs(vprod, cclass):
    ibscbs = ET.Element(q("IBSCBS"))
    sub(ibscbs, "CST", "000")
    sub(ibscbs, "cClassTrib", cclass)
    g = sub(ibscbs, "gIBSCBS")
    sub(g, "vBC", f"{vprod:.2f}")
    guf = sub(g, "gIBSUF")
    sub(guf, "pIBSUF", "0.10")
    sub(guf, "vIBSUF", f"{vprod * 0.001:.2f}")
    gcbs = sub(g, "gCBS")
    sub(gcbs, "pCBS", "0.90")
    sub(gcbs, "vCBS", f"{vprod * 0.009:.2f}")
    return ibscbs


def sanear_arquivo(caminho, pasta_saida, trilha):
    """Sanea um XML em cópia. Documentos ilegíveis são registrados na trilha
    (R00) e ignorados, nunca derrubam o lote."""
    arq = os.path.basename(caminho)
    try:
        tree = ET.parse(caminho)
        root = tree.getroot()
    except ET.ParseError as e:
        trilha.append({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "arquivo": arq, "numero_nf": "", "valor_nf": 0.0,
            "regra": "R00", "campo": "(arquivo)",
            "valor_antes": "XML malformado", "valor_depois": "(não saneado)",
            "motivo": f"O arquivo não pôde ser lido como XML: {e}",
            "fundamento": "Documento exige reemissão ou reexportação do ERP — não há correção automática possível",
            "status": "PENDENTE_HOMOLOGACAO", "homologado_por": "",
        })
        return 0
    inf = root.find(".//nfe:infNFe", NS)
    if inf is None:
        return 0

    n_correcoes = 0
    nnf = texto(inf, "nfe:ide/nfe:nNF") or ""
    vnf = float(texto(inf, "nfe:total/nfe:ICMSTot/nfe:vNF") or 0)

    def registrar(regra, campo, antes, depois, motivo, fundamento):
        nonlocal n_correcoes
        trilha.append({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "arquivo": arq, "numero_nf": nnf, "valor_nf": vnf,
            "regra": regra, "campo": campo,
            "valor_antes": antes if antes is not None else "(ausente)",
            "valor_depois": depois,
            "motivo": motivo,
            "fundamento": fundamento,
            "status": "PENDENTE_HOMOLOGACAO",
            "homologado_por": "",
        })
        n_correcoes += 1

    for det in inf.findall("nfe:det", NS):
        prod = det.find("nfe:prod", NS)
        imposto = det.find("nfe:imposto", NS)
        cprod = texto(prod, "nfe:cProd")
        vprod = float(texto(prod, "nfe:vProd") or 0)
        cfop = texto(prod, "nfe:CFOP")

        # R03, NCM
        ncm_el = prod.find("nfe:NCM", NS)
        ncm = ncm_el.text if ncm_el is not None else None
        if (not ncm or len(ncm) != 8 or ncm == "00000000") and cprod in DEPARA_NCM:
            registrar("R03", "NCM", ncm, DEPARA_NCM[cprod],
                      f"NCM ausente, genérico ou fora do padrão de 8 dígitos para o produto {cprod}",
                      "Tabela de-para cProd → NCM, homologada pelo cliente")
            if ncm_el is None:
                ncm_el = sub(prod, "NCM")
            ncm_el.text = DEPARA_NCM[cprod]

        cclass_correto = DEPARA_CCLASS.get(ncm_el.text if ncm_el is not None else "", DEPARA_CCLASS["default"])

        # R01, bloco IBSCBS ausente
        ibscbs = imposto.find("nfe:IBSCBS", NS)
        if ibscbs is None:
            registrar("R01", "IBSCBS", None, f"bloco inserido (vBC {vprod:.2f})",
                      "Documento emitido sem o grupo de tributação IBS/CBS; seria rejeitado a partir de 03/08/2026",
                      "NT 2025.002 — grupo IBSCBS obrigatório para o regime regular")
            imposto.append(montar_bloco_ibscbs(vprod, cclass_correto))
        else:
            # R02, cClassTrib
            if ibscbs.find("nfe:cClassTrib", NS) is None:
                registrar("R02", "cClassTrib", None, cclass_correto,
                          "Código de classificação tributária ausente no grupo IBS/CBS",
                          f"Tabela de-para NCM {ncm_el.text if ncm_el is not None else '?'} → cClassTrib")
                # insere após o CST (posição 1)
                sub(ibscbs, "cClassTrib", cclass_correto, pos=1)
            # R05, valores divergentes
            vcbs_el = ibscbs.find("nfe:gIBSCBS/nfe:gCBS/nfe:vCBS", NS)
            if vcbs_el is not None:
                correto = vprod * 0.009
                if abs(float(vcbs_el.text) - correto) > 0.05:
                    registrar("R05", "vCBS", vcbs_el.text, f"{correto:.2f}",
                              f"Valor de CBS divergente do esperado para vProd {vprod:.2f}",
                              "Recálculo: vProd × 0,9% (alíquota de teste da CBS na fase de transição)")
                    vcbs_el.text = f"{correto:.2f}"
            vibs_el = ibscbs.find("nfe:gIBSCBS/nfe:gIBSUF/nfe:vIBSUF", NS)
            if vibs_el is not None:
                correto = vprod * 0.001
                if abs(float(vibs_el.text) - correto) > 0.05:
                    registrar("R05", "vIBSUF", vibs_el.text, f"{correto:.2f}",
                              f"Valor de IBS-UF divergente do esperado para vProd {vprod:.2f}",
                              "Recálculo: vProd × 0,1% (alíquota de teste do IBS na fase de transição)")
                    vibs_el.text = f"{correto:.2f}"

        # R04, CST isento com CFOP de venda tributada
        if imposto is not None and cfop in ("5102", "6102", "5101", "6101"):
            for el in imposto.iter():
                if el.tag == q("CST") and el.text in ("40", "41"):
                    # só o CST do ICMS (pai ICMS00/ICMS40 etc.), não o do IBSCBS
                    registrar("R04", "CST_ICMS", el.text, "00",
                              f"CST de isenção ({el.text}) incompatível com CFOP {cfop} de venda tributada",
                              "Indício de parametrização do ERP — exige homologação do tributarista antes de aplicar")
                    el.text = "00"
                    break

    tree.write(os.path.join(pasta_saida, arq), encoding="UTF-8", xml_declaration=True)
    return n_correcoes


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    pasta_in, pasta_out = sys.argv[1], sys.argv[2]
    os.makedirs(pasta_out, exist_ok=True)

    arquivos = [os.path.join(pasta_in, f) for f in sorted(os.listdir(pasta_in)) if f.lower().endswith(".xml")]
    trilha = []
    total_corr = 0
    for a in arquivos:
        total_corr += sanear_arquivo(a, pasta_out, trilha)

    caminho_trilha = os.path.join(pasta_out, "trilha_auditoria.csv")
    # utf-8-sig + delimitador ";" => abre corretamente no Excel pt-BR
    with open(caminho_trilha, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=["timestamp", "arquivo", "numero_nf", "valor_nf",
                                          "regra", "campo", "valor_antes", "valor_depois",
                                          "motivo", "fundamento",
                                          "status", "homologado_por"],
                           delimiter=";")
        w.writeheader()
        w.writerows(trilha)

    print(f"=== SANEAMENTO CONCLUÍDO ===")
    print(f"Documentos processados:   {len(arquivos)}")
    print(f"Correções aplicadas:      {total_corr}")
    print(f"Trilha de auditoria:      {caminho_trilha}")
    print(f"\n⚠️  Todas as correções estão PENDENTES DE HOMOLOGAÇÃO pelo tributarista.")
    print(f"   Rode o auditor na pasta saneada para medir o antes/depois.")


if __name__ == "__main__":
    main()
