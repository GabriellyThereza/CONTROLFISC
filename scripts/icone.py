"""
ICONE · Lordam Intelligence
Gera o ícone do aplicativo em PNG usando apenas a biblioteca padrão
(zlib + struct). Sem Pillow, mantendo a ADR-002.

Desenho: quadrado tinta com cantos arredondados, letra "L" em papel e
um ponto âmbar, a mesma marca da barra de título do sistema.
"""
import struct
import zlib

TINTA = (20, 24, 31)
PAPEL = (247, 246, 242)
AMBAR = (242, 184, 75)


def _dentro_arredondado(x, y, lado, raio):
    """True se o pixel está dentro do quadrado de cantos arredondados."""
    cx = min(max(x, raio), lado - raio)
    cy = min(max(y, raio), lado - raio)
    dx, dy = x - cx, y - cy
    return dx * dx + dy * dy <= raio * raio


def _cobertura(x, y, lado, raio, amostras=4):
    """Antialiasing por supersampling: fração do pixel dentro da forma."""
    dentro = 0
    passo = 1.0 / amostras
    for i in range(amostras):
        for j in range(amostras):
            if _dentro_arredondado(x + (i + 0.5) * passo, y + (j + 0.5) * passo, lado, raio):
                dentro += 1
    return dentro / (amostras * amostras)


def _mistura(fundo, frente, alfa):
    return tuple(round(f * (1 - alfa) + t * alfa) for f, t in zip(fundo, frente))


def desenhar(lado):
    """Devolve uma matriz RGBA (lista de linhas de bytes)."""
    raio = round(lado * 0.22)

    # geometria do "L" e do ponto, proporcional ao lado
    hl = round(lado * 0.50)          # altura da letra
    top = round(lado * 0.26)
    esq = round(lado * 0.30)
    esp = max(2, round(lado * 0.085))  # espessura da haste
    base_larg = round(lado * 0.24)     # largura da base do L

    d_r = max(2, round(lado * 0.055))  # raio do ponto
    d_cx = esq + base_larg + round(lado * 0.115)
    d_cy = top + hl - esp // 2

    linhas = []
    for y in range(lado):
        linha = bytearray()
        for x in range(lado):
            cob = _cobertura(x, y, lado, raio)
            if cob <= 0:
                linha += bytes((0, 0, 0, 0))
                continue

            cor = TINTA

            # haste vertical do L
            if esq <= x < esq + esp and top <= y < top + hl:
                cor = PAPEL
            # base horizontal do L
            elif esq <= x < esq + base_larg and top + hl - esp <= y < top + hl:
                cor = PAPEL
            else:
                # ponto âmbar (círculo suave)
                dx, dy = x + 0.5 - d_cx, y + 0.5 - d_cy
                dist = (dx * dx + dy * dy) ** 0.5
                if dist <= d_r - 0.5:
                    cor = AMBAR
                elif dist < d_r + 0.5:
                    cor = _mistura(TINTA, AMBAR, d_r + 0.5 - dist)

            a = round(255 * cob)
            linha += bytes((cor[0], cor[1], cor[2], a))
        linhas.append(bytes(linha))
    return linhas


def _pedaco(tipo, dados):
    c = tipo + dados
    return struct.pack(">I", len(dados)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)


def gravar_png(caminho, lado):
    linhas = desenhar(lado)
    bruto = b"".join(b"\x00" + ln for ln in linhas)  # filtro 0 por linha
    png = b"\x89PNG\r\n\x1a\n"
    png += _pedaco(b"IHDR", struct.pack(">IIBBBBB", lado, lado, 8, 6, 0, 0, 0))
    png += _pedaco(b"IDAT", zlib.compress(bruto, 9))
    png += _pedaco(b"IEND", b"")
    with open(caminho, "wb") as f:
        f.write(png)
    return caminho


if __name__ == "__main__":
    import sys
    lado = int(sys.argv[1]) if len(sys.argv) > 1 else 512
    saida = sys.argv[2] if len(sys.argv) > 2 else "icone.png"
    gravar_png(saida, lado)
    print(f"{saida} ({lado}x{lado})")
