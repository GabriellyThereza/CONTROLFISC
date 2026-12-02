"""
CADASTRO · Lordam Intelligence (Fase 1 · ingestão do ERP)
==========================================================
Lê a extração do cadastro de produtos/serviços do ERP e cruza com os
documentos efetivamente emitidos.

Por que isso importa comercialmente: corrigir a nota já emitida sem corrigir o
cadastro significa que a PRÓXIMA nota sai errada de novo. O erro nasce no ERP.

Formatos aceitos: CSV ou TXT, delimitador `;` ou `,`, com ou sem BOM.
Colunas reconhecidas (nome flexível, sem acento e caixa livre):
    cProd | codigo | codigo_produto        → código interno do item
    xProd | descricao | produto            → descrição
    NCM                                     → código NCM (8 dígitos)
    CST | cst_icms                          → CST do ICMS
    cClassTrib | classtrib                  → classificação tributária IBS/CBS
    CFOP | cfop_padrao                      → CFOP padrão de venda
    ativo | situacao                        → S/N (opcional)

Regras de auditoria do cadastro:
    C01  NCM ausente, inválido ou genérico no cadastro          [Crítico]
    C02  cClassTrib ausente no cadastro                         [Crítico]
    C03  Item emitido com NCM diferente do cadastrado           [Alto]
    C04  Item emitido que não existe no cadastro                [Alto]
    C05  CST do cadastro incompatível com o CFOP padrão         [Médio]
    C06  Item ativo no cadastro sem emissão no período          [Informativo]

Uso:
    from cadastro import ler_cadastro, auditar_cadastro
    itens = ler_cadastro("cadastro.csv")
    res = auditar_cadastro(itens, emissoes)   # emissoes vem do auditor_nfe
"""
import csv
import io
import os

REGRAS_CADASTRO = {
    "C01": ("NCM ausente, inválido ou genérico no cadastro", "critico",
            "Todo documento emitido com este item herda o erro. Compromete enquadramento e crédito."),
    "C02": ("cClassTrib ausente no cadastro", "critico",
            "Emissão será rejeitada a partir de 03/08/2026 para todo item sem classificação."),
    "C03": ("Item emitido com NCM diferente do cadastrado", "alto",
            "Divergência entre ERP e documento transmitido. Indício de parametrização paralela."),
    "C04": ("Item emitido que não existe no cadastro", "alto",
            "Emissão fora do cadastro homologado. Não há como garantir a classificação."),
    "C05": ("CST do cadastro incompatível com o CFOP padrão", "medio",
            "Erro de parametrização que se repete em toda emissão do item."),
    "C06": ("Item ativo no cadastro sem emissão no período", "informativo",
            "Não é erro, mas amplia a superfície de risco: pode ser emitido a qualquer momento."),
}

# nomes alternativos aceitos para cada campo canônico
ALIAS = {
    "cprod": "cprod", "codigo": "cprod", "codigo_produto": "cprod", "cod": "cprod",
    "xprod": "xprod", "descricao": "xprod", "produto": "xprod", "desc": "xprod",
    "ncm": "ncm",
    "cst": "cst", "cst_icms": "cst", "csticms": "cst",
    "cclasstrib": "cclasstrib", "classtrib": "cclasstrib", "class_trib": "cclasstrib",
    "cfop": "cfop", "cfop_padrao": "cfop", "cfoppadrao": "cfop",
    "ativo": "ativo", "situacao": "ativo",
}

CFOP_VENDA_TRIBUTADA = ("5101", "5102", "6101", "6102")
CST_ISENTO = ("40", "41")


def _normaliza(nome):
    import unicodedata
    s = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode()
    return s.strip().lower().replace(" ", "_").replace("-", "_")


def _detecta_delimitador(amostra):
    ponto_virgula = amostra.count(";")
    virgula = amostra.count(",")
    return ";" if ponto_virgula >= virgula else ","


def ler_cadastro(caminho_ou_bytes):
    """Lê o CSV do ERP e devolve lista de dicts canônicos. Tolerante a formato."""
    if isinstance(caminho_ou_bytes, (bytes, bytearray)):
        texto = caminho_ou_bytes.decode("utf-8-sig", errors="replace")
    else:
        with open(caminho_ou_bytes, "rb") as f:
            texto = f.read().decode("utf-8-sig", errors="replace")

    if not texto.strip():
        return []

    delim = _detecta_delimitador(texto[:4000])
    leitor = csv.DictReader(io.StringIO(texto), delimiter=delim)

    itens = []
    for linha in leitor:
        item = {}
        for chave, valor in linha.items():
            canonico = ALIAS.get(_normaliza(chave))
            if canonico:
                item[canonico] = (valor or "").strip()
        if item.get("cprod"):
            item.setdefault("ativo", "S")
            itens.append(item)
    return itens


def _ncm_invalido(ncm):
    return (not ncm) or (not ncm.isdigit()) or len(ncm) != 8 or ncm == "00000000"


def auditar_cadastro(itens, emissoes=None):
    """
    itens    : saída de ler_cadastro()
    emissoes : dict {cProd: {"ncms": set(), "valor": float, "notas": int}}
               construído a partir dos XMLs (ver auditor_nfe.coletar_emissoes)

    Retorna dict consolidado com achados por regra e por item.
    """
    emissoes = emissoes or {}
    achados = []          # (codigo_regra, cprod, detalhe, valor_exposto)
    por_regra = {r: 0 for r in REGRAS_CADASTRO}
    valor_por_regra = {r: 0.0 for r in REGRAS_CADASTRO}

    cadastrados = {i["cprod"] for i in itens}

    for item in itens:
        cprod = item["cprod"]
        emitido = emissoes.get(cprod)
        valor = emitido["valor"] if emitido else 0.0

        ncm = item.get("ncm", "")
        if _ncm_invalido(ncm):
            achados.append(("C01", cprod, f"NCM '{ncm or '(vazio)'}'", valor))
            por_regra["C01"] += 1
            valor_por_regra["C01"] += valor

        if not item.get("cclasstrib"):
            achados.append(("C02", cprod, "cClassTrib vazio", valor))
            por_regra["C02"] += 1
            valor_por_regra["C02"] += valor

        if emitido and not _ncm_invalido(ncm):
            divergentes = {n for n in emitido["ncms"] if n and n != ncm}
            if divergentes:
                achados.append(("C03", cprod,
                                f"cadastro {ncm} × emitido {', '.join(sorted(divergentes))}", valor))
                por_regra["C03"] += 1
                valor_por_regra["C03"] += valor

        cst = item.get("cst", "")
        cfop = item.get("cfop", "")
        if cst in CST_ISENTO and cfop in CFOP_VENDA_TRIBUTADA:
            achados.append(("C05", cprod, f"CST {cst} com CFOP {cfop}", valor))
            por_regra["C05"] += 1
            valor_por_regra["C05"] += valor

        if item.get("ativo", "S").upper().startswith("S") and not emitido:
            achados.append(("C06", cprod, "ativo, sem emissão no período", 0.0))
            por_regra["C06"] += 1

    # C04, emitido fora do cadastro
    for cprod, dados in emissoes.items():
        if cprod not in cadastrados:
            achados.append(("C04", cprod, "emitido sem constar no cadastro", dados["valor"]))
            por_regra["C04"] += 1
            valor_por_regra["C04"] += dados["valor"]

    itens_com_achado = {a[1] for a in achados if a[0] != "C06"}
    total = len(itens)

    return {
        "total_itens": total,
        "itens_com_achado": len(itens_com_achado),
        "pct_itens_risco": round(100 * len(itens_com_achado) / total, 1) if total else 0.0,
        "por_regra": por_regra,
        "valor_por_regra": {k: round(v, 2) for k, v in valor_por_regra.items()},
        "valor_exposto": round(sum(valor_por_regra[r] for r in ("C01", "C02", "C03", "C04")), 2),
        "achados": achados,
    }
