"""
IMPACTO · Lordam Intelligence
==============================
Traduz achados técnicos em consequência financeira e retorno da correção.
É o módulo que responde às duas perguntas de um CFO:

    "O que acontece se eu não fizer nada?"
    "Quanto vale corrigir?"

PRINCÍPIO DE INTEGRIDADE: nenhum número aqui é apresentado como certeza.
Todos derivam de premissas explícitas, editáveis e declaradas no relatório.
Percentuais de multa e alíquotas NÃO são presumidos pelo sistema, são
parâmetros a validar com o tributarista responsável.
"""
from datetime import date

# ------------------------------------------------------------ premissas
PREMISSAS_PADRAO = {
    # dias úteis de faturamento perdidos por rejeição em massa até correção emergencial
    "dias_travados_cenario": 3,
    # dias corridos do período auditado (para faturamento diário médio)
    "dias_periodo": 180,
    # alíquota de referência do IVA Dual (parâmetro; ver limites)
    "aliquota_iva": 0.265,
    # percentual da base exposta que, historicamente, vira glosa de crédito
    # PARÂMETRO CONSERVADOR, deve ser calibrado com o tributarista
    "pct_glosa_credito": 0.05,
    # investimento no projeto (fases 1 + 2), para o cálculo de retorno
    "investimento_projeto": 90000.0,
}

DATA_CORTE_REJEICAO = date(2026, 8, 3)


def _brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def calcular(res_auditoria, res_cadastro=None, premissas=None):
    """
    res_auditoria : saída de auditor_nfe.consolidar()
    res_cadastro  : saída de cadastro.auditar_cadastro() (opcional)
    premissas     : dict sobrescrevendo PREMISSAS_PADRAO
    """
    p = dict(PREMISSAS_PADRAO)
    p.update(premissas or {})

    faturamento = res_auditoria["valor_total"]
    exposto_rejeicao = res_auditoria["valor_em_risco_rejeicao"]
    dias_periodo = max(p["dias_periodo"], 1)
    fat_diario = faturamento / dias_periodo

    # --- Consequência 1: emissão travada a partir de 03/08/2026
    faturamento_travado = fat_diario * p["dias_travados_cenario"]

    # --- Consequência 2: base transmitida com erro, sujeita a cruzamento em 2027
    # Usa o valor das notas com QUALQUER achado. Não somamos a exposição do
    # cadastro: ela recai sobre as MESMAS notas (o item errado gerou a nota errada).
    # Somar as duas grandezas contaria o mesmo faturamento duas vezes.
    base_sujeita_cruzamento = res_auditoria.get("valor_notas_com_achado", exposto_rejeicao)
    base_sujeita_cruzamento = min(base_sujeita_cruzamento, faturamento)
    faturamento_itens_cadastro_incorreto = (
        min(res_cadastro.get("valor_exposto", 0.0), faturamento) if res_cadastro else 0.0)

    # --- Consequência 3: glosa de crédito estimada (parâmetro conservador)
    glosa_estimada = base_sujeita_cruzamento * p["pct_glosa_credito"]

    # --- Consequência 4: reincidência (o erro volta se o cadastro não for corrigido)
    itens_cadastro_criticos = 0
    if res_cadastro:
        itens_cadastro_criticos = (res_cadastro["por_regra"].get("C01", 0)
                                   + res_cadastro["por_regra"].get("C02", 0))

    dias_ate_corte = (DATA_CORTE_REJEICAO - date.today()).days

    exposicao_total = faturamento_travado + glosa_estimada
    investimento = p["investimento_projeto"]
    retorno = (exposicao_total / investimento) if investimento else 0.0
    dias_de_faturamento_equivalente = investimento / fat_diario if fat_diario else 0.0

    return {
        "gerado_em": date.today().isoformat(),
        "dias_ate_corte": dias_ate_corte,
        "faturamento_periodo": round(faturamento, 2),
        "faturamento_diario": round(fat_diario, 2),
        "exposto_rejeicao": round(exposto_rejeicao, 2),
        "faturamento_travado": round(faturamento_travado, 2),
        "base_sujeita_cruzamento": round(base_sujeita_cruzamento, 2),
        "faturamento_itens_cadastro_incorreto": round(faturamento_itens_cadastro_incorreto, 2),
        "glosa_estimada": round(glosa_estimada, 2),
        "itens_cadastro_criticos": itens_cadastro_criticos,
        "exposicao_total": round(exposicao_total, 2),
        "investimento": round(investimento, 2),
        "retorno_x": round(retorno, 1),
        "dias_faturamento_equivalente": round(dias_de_faturamento_equivalente, 1),
        "premissas": p,
    }


# ---------------------------------------------------- narrativa executiva
def consequencias(imp):
    """Lista de (título, valor, explicação) para o slide 'se nada for feito'."""
    return [
        ("Emissão bloqueada",
         _brl(imp["faturamento_travado"]),
         f"Estimativa de {imp['premissas']['dias_travados_cenario']} dias de faturamento retido "
         f"caso as notas passem a ser rejeitadas em 03/08/2026 e a correção seja emergencial."),
        ("Base exposta a cruzamento",
         _brl(imp["base_sujeita_cruzamento"]),
         "Valor dos documentos transmitidos com inconsistência, sujeitos a verificação eletrônica "
         "a partir de 2027."),
        ("Glosa de crédito estimada",
         _brl(imp["glosa_estimada"]),
         f"Aplicação de {imp['premissas']['pct_glosa_credito']*100:.0f}% sobre a base exposta. "
         f"Parâmetro conservador, a calibrar com o tributarista."),
        ("Reincidência do erro",
         f"{imp['itens_cadastro_criticos']} itens",
         "Itens com falha crítica no cadastro do ERP. Sem correção na origem, toda nova emissão "
         "reproduz o mesmo erro."),
    ]


def beneficios(imp):
    """Lista de (título, descrição) para o slide 'quando corrigido'."""
    return [
        ("Emissão assegurada",
         "Documentos aptos à transmissão após 03/08/2026. O faturamento não para."),
        ("Cadastro corrigido na origem",
         "O erro deixa de se reproduzir a cada nova nota. A correção é permanente, não pontual."),
        ("Trilha de auditoria completa",
         "Cada alteração registrada com motivo, fundamento e homologação, prova documental "
         "em caso de fiscalização."),
        ("Crédito de IBS/CBS preservado",
         "Classificação consistente sustenta a apuração e o crédito do adquirente."),
        ("Preparação para o split payment",
         "Projeção do impacto no capital de giro antes de 2027, com tempo para ajustar o caixa."),
    ]


def limites():
    """Limites do modelo, declarados no relatório, não escondidos."""
    return [
        "Os valores de exposição são estimativas de ordem de grandeza, não apuração fiscal.",
        "Percentuais de multa e glosa não são presumidos pelo sistema: são parâmetros que devem "
        "ser calibrados pelo tributarista responsável.",
        "O cálculo de faturamento travado assume correção emergencial; o impacto real depende da "
        "capacidade de resposta da equipe fiscal e de TI.",
        "A alíquota de referência do IVA Dual é parâmetro sujeito a regulamentação.",
        "A análise cobre NF-e modelo 55 e a extração de cadastro fornecida. Outros documentos e "
        "sistemas não estão no escopo desta versão.",
    ]
