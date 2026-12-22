"""Generate the three discrete operating points for each schema from public counts."""

from .semantic_tables import rows

NAMES = {"mimic_iv": "MIMIC-IV", "eicu": "eICU", "mimic_iii": "MIMIC-III"}
COLORS = ("#125882", "#ab4d12", "#087561")


def plot(data):
    values = rows(data)
    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1130 488" width="1130" height="488" role="img" aria-labelledby="title desc">',
        '<title id="title">Cobertura e risco de discordância por esquema</title>',
        '<desc id="desc">Três regras de aceitação do SQL de R1. A exigência de repetição textual reduz a cobertura. No eICU o risco volta a subir com a exigência mais restritiva.</desc>',
        '<rect width="1130" height="488" fill="#fff"/>',
        '<g font-family="Arial, sans-serif" font-size="15" fill="#1c3040">',
        '<text x="26" y="34" font-weight="bold" font-size="23">O custo de exigir que o SQL se repita</text>',
        '<text x="26" y="62">Luna D.1  ·  Risco entre execuções concluídas (%)  ×  Cobertura sobre todas as perguntas (%)</text>',
    ]
    for i, (db, name) in enumerate(NAMES.items()):
        lines.append(f'<g transform="translate({58 + 367 * i},110)">')
        lines.append(f'<text y="-9" font-weight="bold" font-size="18">{name}</text>')
        for tick in (0, 10, 20, 30, 40, 50):
            y = 205 - 3.8 * tick
            lines.append(f'<path d="M0 {y}h300" stroke="#dce4e9"/>')
            lines.append(
                f'<text x="-8" y="{y + 5}" text-anchor="end" fill="#455e6f">{tick}</text>'
            )
        for tick in (0, 25, 50, 75, 100):
            lines.append(
                f'<text x="{3 * tick}" y="229" fill="#455e6f" text-anchor="middle">{tick}</text>'
            )
        points = [
            r for r in values if r["dataset"] == db and r["policy"] != "refuse_all"
        ]
        path = " ".join(
            f"{3 * float(r['coverage_pct']):.2f},{205 - 3.8 * float(r['risk_pct']):.2f}"
            for r in points
        )
        lines.append(
            f'<polyline points="{path}" stroke="#687e8c" stroke-width="1.8" fill="none"/>'
        )
        for j, (color, label, row) in enumerate(
            zip(COLORS, ("R1", "≥ 2 iguais", "3 iguais"), points, strict=True)
        ):
            x, y = float(row["coverage_pct"]), float(row["risk_pct"])
            lines.append(
                f'<circle cx="{3 * x:.2f}" cy="{205 - 3.8 * y:.2f}" r="6.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>'
            )
            lines.append(
                f'<text y="{256 + 23 * j}" fill="{color}" font-weight="bold">{label}</text>'
            )
            text = f"{x:.1f}% cob.    {y:.1f}% risco".replace(".", ",")
            lines.append(
                f'<text x="300" y="{256 + 23 * j}" text-anchor="end">{text}</text>'
            )
        lines.append("</g>")
    lines.extend(
        [
            '<text x="26" y="446">Simulação com R1 fixo. Os pontos representam decisões discretas, sem estimativas entre limiares.</text>',
            '<text x="26" y="471">Recusar tudo dá cobertura zero e risco indefinido. Discordância com a referência não mede dano clínico.</text>',
            "</g></svg>",
        ]
    )
    return ("\n".join(lines) + "\n").encode()
