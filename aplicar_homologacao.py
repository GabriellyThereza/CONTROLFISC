"""
APLICAR HOMOLOGAÇÃO · ControlFisc
=========================================
Recebe o `decisao_homologacao_*.json` assinado pelo tributarista e carimba a
trilha de auditoria da análise correspondente.

Uso:
    python3 aplicar_homologacao.py <pasta_da_analise> <decisao.json>

Exemplo:
    python3 aplicar_homologacao.py workspace/20260710-140000 ~/Downloads/decisao_homologacao_20260710-140000.json

Gera, na pasta da análise:
    trilha_homologada.csv  , trilha com status APROVADA/REJEITADA e responsável
    trilha_homologada.xlsx , mesma trilha, formatada
    homologacao.json       , o registro da decisão (quem, quando, o quê)

Se a trilha tiver sido alterada depois da assinatura, o comando recusa e
não grava nada. É o que dá valor probatório à homologação.
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))

from homologacao import aplicar_decisao, impressao_digital  # noqa: E402
from planilha import escrever_trilha  # noqa: E402

CAMPOS = ["timestamp", "arquivo", "numero_nf", "valor_nf", "regra", "campo",
          "valor_antes", "valor_depois", "motivo", "fundamento",
          "status", "homologado_por", "data_homologacao", "motivo_rejeicao"]


def ler_trilha(caminho):
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)

    pasta, decisao = sys.argv[1], sys.argv[2]
    origem = os.path.join(pasta, "trilha_auditoria.csv")

    if not os.path.isfile(origem):
        sys.exit(f"ERRO: não encontrei {origem}")
    if not os.path.isfile(decisao):
        sys.exit(f"ERRO: não encontrei {decisao}")

    trilha = ler_trilha(origem)
    print(f"  Trilha:  {len(trilha)} correções")
    print(f"  Digital: {impressao_digital(trilha)[:32]}…")

    try:
        r = aplicar_decisao(trilha, decisao)
    except ValueError as e:
        print("\n  RECUSADO, a decisão não corresponde a esta trilha.")
        print(f"  {e}\n")
        print("  Nada foi gravado. Gere um novo pacote de homologação a partir")
        print("  da trilha atual e reenvie ao tributarista.")
        sys.exit(2)

    saida_csv = os.path.join(pasta, "trilha_homologada.csv")
    with open(saida_csv, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for t in trilha:
            w.writerow({c: t.get(c, "") for c in CAMPOS})

    saida_xlsx = os.path.join(pasta, "trilha_homologada.xlsx")
    escrever_trilha(saida_xlsx, trilha, cliente=r["homologado_por"])

    registro = os.path.join(pasta, "homologacao.json")
    with open(registro, "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=2)

    print()
    print(f"  Homologado por: {r['homologado_por']} ({r['registro']})")
    print(f"  Data:           {r['data']}")
    print(f"  Aprovadas:      {r['aprovadas']}")
    print(f"  Rejeitadas:     {r['rejeitadas']}")
    print(f"  Pendentes:      {r['pendentes']}")
    print()
    if r["pendentes"]:
        print("  ATENÇÃO: há correções sem decisão. Não aplique no ERP.")
    print(f"  Gravado: {saida_csv}")
    print(f"           {saida_xlsx}")
    print(f"           {registro}")


if __name__ == "__main__":
    main()
