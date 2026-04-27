from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich import box

from models import Scenario, MercyPlan, EffectivenessReport

console = Console()


def _score_color(score: float) -> str:
    if score >= 7.5:
        return "bold green"
    elif score >= 5.0:
        return "bold yellow"
    elif score >= 3.0:
        return "bold orange1"
    return "bold red"


def print_scenario(scenario: Scenario) -> None:
    lines = [
        f"[bold]ID:[/bold] {scenario.id}",
        f"[bold]Type:[/bold] {scenario.context_type}",
        f"[bold]Description:[/bold] {scenario.description}",
    ]
    if scenario.variables:
        vars_str = ", ".join(f"{k}={v}" for k, v in scenario.variables.items())
        lines.append(f"[bold]Variables:[/bold] {vars_str}")
    if scenario.constraints:
        lines.append(f"[bold]Constraints:[/bold]")
        for c in scenario.constraints:
            lines.append(f"  • {c}")
    console.print(Panel("\n".join(lines), title=f"[cyan]{scenario.name}[/cyan]", expand=False))


def print_plan(plan: MercyPlan) -> None:
    lines = [
        f"[bold]ID:[/bold] {plan.id}",
        f"[bold]Approach:[/bold] {plan.approach}",
        f"[bold]Timeline:[/bold] {plan.timeline_days} days",
        f"[bold]Description:[/bold] {plan.description}",
    ]
    if plan.resources:
        lines.append("[bold]Resources:[/bold]")
        for r in plan.resources:
            lines.append(f"  • {r}")
    if plan.objectives:
        lines.append("[bold]Objectives:[/bold]")
        for o in plan.objectives:
            lines.append(f"  • {o}")
    console.print(Panel("\n".join(lines), title=f"[cyan]{plan.name}[/cyan]", expand=False))


def print_report(report: EffectivenessReport) -> None:
    score_style = _score_color(report.effectiveness_score)
    score_text = Text(f"{report.effectiveness_score:.1f} / 10.0", style=score_style)

    header_lines = [
        f"[bold]Plan:[/bold] {report.plan_name}",
        f"[bold]Effectiveness:[/bold] ",
        f"[bold]Confidence:[/bold] {report.confidence.upper()}",
        f"[bold]Generated:[/bold] {report.generated_at[:19].replace('T', ' ')}",
    ]

    console.print()
    console.print(Panel(
        "\n".join(header_lines),
        title="[bold cyan]EFFECTIVENESS REPORT[/bold cyan]",
        expand=False
    ))
    console.print(f"  Effectiveness Score: ", end="")
    console.print(score_text)

    # Predicted outcomes
    outcomes_table = Table(box=box.SIMPLE, show_header=False, expand=False)
    outcomes_table.add_column("", style="green")
    for o in report.predicted_outcomes:
        outcomes_table.add_row(f"✓ {o}")
    console.print(Panel(outcomes_table, title="[green]Predicted Outcomes[/green]", expand=False))

    # Risks
    risks_table = Table(box=box.SIMPLE, show_header=False, expand=False)
    risks_table.add_column("", style="red")
    for r in report.risks:
        risks_table.add_row(f"⚠ {r}")
    console.print(Panel(risks_table, title="[red]Risks[/red]", expand=False))

    # Recommendations
    rec_table = Table(box=box.SIMPLE, show_header=False, expand=False)
    rec_table.add_column("", style="blue")
    for i, r in enumerate(report.recommendations, 1):
        rec_table.add_row(f"{i}. {r}")
    console.print(Panel(rec_table, title="[blue]Recommendations[/blue]", expand=False))

    # Narrative
    console.print(Panel(
        report.simulation_narrative,
        title="[magenta]Simulation Narrative[/magenta]",
        expand=False
    ))


def print_comparison(comparison: list[dict]) -> None:
    table = Table(title="Plan Comparison", box=box.ROUNDED)
    table.add_column("Rank", justify="center", style="bold")
    table.add_column("Plan", style="cyan")
    table.add_column("Score", justify="center")
    table.add_column("Key Advantage", style="green")
    table.add_column("Key Weakness", style="red")

    for item in comparison:
        score = item.get("effectiveness_score", 0)
        score_style = _score_color(score)
        table.add_row(
            f"#{item['rank']}",
            item["plan_name"],
            Text(f"{score:.1f}", style=score_style),
            item.get("key_advantage", ""),
            item.get("key_weakness", ""),
        )
    console.print(table)


def _speed_bar(speed_mph: float | None, lo: float = 3.0, hi: float = 12.0, width: int = 10) -> str:
    """Unicode block bar scaled between lo and hi mph."""
    BLOCKS = " ▏▎▍▌▋▊▉█"
    if speed_mph is None:
        return " " * width
    frac = max(0.0, min(1.0, (speed_mph - lo) / (hi - lo)))
    cells = int(round(frac * width * 8))
    full, partial = divmod(cells, 8)
    bar = "█" * full + (BLOCKS[partial] if partial and full < width else "")
    return bar.ljust(width)


def _trend_arrow(delta: float | None) -> tuple[str, str]:
    """Return (arrow, color) for a speed delta."""
    if delta is None:
        return "  —", "dim"
    if delta > 0.4:
        return f"↑ +{delta:.1f}", "green"
    if delta < -0.4:
        return f"↓ {delta:.1f}", "red"
    return f"→ {delta:+.1f}", "dim"


def print_wind_trend(report: dict) -> None:
    """Render KBWG wind trend analysis with Rich tables."""
    station = report["station"]
    current_year = report["current_year"]
    hist_years = report["hist_years"]
    monthly_hist = report["monthly_hist"]
    monthly_current = report["monthly_current"]
    annual = report["annual"]
    ytd = report["ytd_summary"]

    hist_label = f"{hist_years[0]}–{hist_years[-1]}" if hist_years else "N/A"
    month_names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    # ── Header ────────────────────────────────────────────────────────────────
    console.print(Panel(
        f"[bold cyan]KBWG — Bowling Green, KY  ·  Wind Trend Analysis[/bold cyan]\n"
        f"[dim]ASOS station {station}  ·  Iowa Environmental Mesonet[/dim]\n"
        f"[dim]Baseline {hist_label}  vs  {current_year} year-to-date[/dim]",
        expand=False,
    ))

    # ── YTD headline ──────────────────────────────────────────────────────────
    h_avg = ytd.get("hist_avg_mph")
    c_avg = ytd.get("curr_avg_mph")
    h_calm = ytd.get("hist_calm_pct")
    c_calm = ytd.get("curr_calm_pct")
    months_covered = ", ".join(month_names[m] for m in ytd.get("months", []))

    ytd_table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    ytd_table.add_column("metric", style="bold", width=14)
    ytd_table.add_column(f"{current_year} YTD", justify="right", width=10)
    ytd_table.add_column("5-yr avg", justify="right", style="dim", width=10)
    ytd_table.add_column("change", justify="left", width=12)

    if h_avg is not None and c_avg is not None:
        arrow, col = _trend_arrow(c_avg - h_avg)
        ytd_table.add_row(
            "Avg speed",
            f"[bold]{c_avg:.1f} mph[/bold]",
            f"{h_avg:.1f} mph",
            f"[{col}]{arrow} mph[/{col}]",
        )
    if h_calm is not None and c_calm is not None:
        arrow, col = _trend_arrow(c_calm - h_calm)
        ytd_table.add_row(
            "Calm hours",
            f"[bold]{c_calm:.1f}%[/bold]",
            f"{h_calm:.1f}%",
            f"[{col}]{arrow} pp[/{col}]",
        )

    console.print(Panel(
        ytd_table,
        title=f"[bold yellow]YTD Snapshot  ({months_covered})[/bold yellow]",
        expand=False,
    ))

    # ── Annual summary ────────────────────────────────────────────────────────
    all_avgs = [
        a["avg_speed_mph"] for a in annual.values()
        if a.get("avg_speed_mph") is not None
    ]
    bar_lo = max(0.0, min(all_avgs) - 1) if all_avgs else 3.0
    bar_hi = max(all_avgs) + 1 if all_avgs else 12.0

    ann_table = Table(
        title="Year-by-Year Summary", box=box.SIMPLE_HEAD,
        header_style="bold cyan", show_edge=False,
    )
    ann_table.add_column("Year", style="bold", width=9)
    ann_table.add_column("Avg mph", justify="right", width=9)
    ann_table.add_column("", width=12)          # bar
    ann_table.add_column("Max mph", justify="right", width=9)
    ann_table.add_column("Calm %", justify="right", width=9)
    ann_table.add_column("Dir", justify="center", width=5)

    for year in hist_years + [current_year]:
        a = annual.get(year)
        if not a:
            continue
        is_curr = year == current_year
        label = f"[bold yellow]{year} ▸[/bold yellow]" if is_curr else str(year)
        avg_v = a["avg_speed_mph"]
        avg_s = f"{avg_v:.1f}" if avg_v is not None else "—"
        bar_s = f"[cyan]{_speed_bar(avg_v, bar_lo, bar_hi, 10)}[/cyan]"
        mx_s = f"{a['max_speed_mph']:.1f}" if a["max_speed_mph"] is not None else "—"
        calm_s = f"{a['calm_pct']:.1f}%" if a["calm_pct"] is not None else "—"
        dir_s = a["prevailing_dir"] or "—"
        if is_curr:
            avg_s = f"[bold yellow]{avg_s}[/bold yellow]"
            mx_s = f"[bold yellow]{mx_s}[/bold yellow]"
            calm_s = f"[bold yellow]{calm_s}[/bold yellow]"
        ann_table.add_row(label, avg_s, bar_s, mx_s, calm_s, dir_s)

    console.print(ann_table)
    console.print(f"[dim]  ▸ = {current_year} partial year (YTD)  ·  bar scaled to data range[/dim]\n")

    # ── Monthly comparison ────────────────────────────────────────────────────
    mon_table = Table(
        title=f"Month-by-Month  ·  {current_year} vs 5-yr Avg",
        box=box.SIMPLE_HEAD, header_style="bold cyan", show_edge=False,
    )
    mon_table.add_column("Month", width=6)
    mon_table.add_column(f"{current_year}", justify="right", width=8)
    mon_table.add_column("Hist avg", justify="right", style="dim", width=9)
    mon_table.add_column("Change", justify="left", width=12)
    mon_table.add_column("Calm", justify="right", width=7)
    mon_table.add_column("Dir", justify="center", width=5)

    for month in sorted(monthly_hist.keys()):
        hist = monthly_hist[month]
        curr = monthly_current.get(month)
        h_avg_m = hist.get("avg_speed_mph")
        c_avg_m = curr["avg_speed_mph"] if curr else None

        curr_s = f"[bold]{c_avg_m:.1f}[/bold]" if c_avg_m is not None else "[dim]—[/dim]"
        hist_s = f"{h_avg_m:.1f}" if h_avg_m is not None else "—"

        delta = (c_avg_m - h_avg_m) if (c_avg_m is not None and h_avg_m is not None) else None
        arrow, col = _trend_arrow(delta)
        change_s = f"[{col}]{arrow}[/{col}]" if curr else "[dim]—[/dim]"

        c_calm_m = curr["calm_pct"] if curr else None
        calm_s = f"{c_calm_m:.0f}%" if c_calm_m is not None else "[dim]—[/dim]"

        c_dir = (curr["prevailing_dir"] or "—") if curr else "—"
        dir_s = c_dir if curr else f"[dim]{hist.get('prevailing_dir', '—')}[/dim]"

        mon_table.add_row(
            month_names[month], curr_s, hist_s, change_s, calm_s, dir_s,
            style="" if curr else "dim",
        )

    console.print(mon_table)
    console.print("[dim]  Change = vs 5-yr historical avg  ·  Calm = < 3 kt  ·  Dir = prevailing[/dim]\n")


def print_scenarios_table(scenarios: list[Scenario]) -> None:
    if not scenarios:
        console.print("[yellow]No scenarios found. Create one with: scenario new[/yellow]")
        return
    table = Table(title="Saved Scenarios", box=box.ROUNDED)
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Type")
    table.add_column("Created")
    for s in scenarios:
        table.add_row(s.id, s.name, s.context_type, s.created_at[:10])
    console.print(table)


def print_plans_table(plans: list[MercyPlan]) -> None:
    if not plans:
        console.print("[yellow]No plans found. Create one with: plan new <scenario-id>[/yellow]")
        return
    table = Table(title="Mercy Operation Plans", box=box.ROUNDED)
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Approach")
    table.add_column("Timeline")
    table.add_column("Created")
    for p in plans:
        table.add_row(p.id, p.name, p.approach, f"{p.timeline_days}d", p.created_at[:10])
    console.print(table)
