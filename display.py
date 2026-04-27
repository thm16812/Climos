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


def print_wind_trend(report: dict) -> None:
    """Render KBWG wind trend analysis with Rich tables."""
    from rich.text import Text

    station = report["station"]
    current_year = report["current_year"]
    hist_years = report["hist_years"]
    monthly_hist = report["monthly_hist"]
    monthly_current = report["monthly_current"]
    annual = report["annual"]
    ytd = report["ytd_summary"]

    hist_label = f"{hist_years[0]}–{hist_years[-1]}" if hist_years else "N/A"

    console.print(Panel(
        f"[bold cyan]KBWG Wind Trend Analysis — Bowling Green, KY[/bold cyan]\n"
        f"[dim]ASOS Station {station} · Iowa Environmental Mesonet[/dim]\n"
        f"[dim]Historical baseline: {hist_label}  ·  Current: {current_year} YTD[/dim]",
        expand=False,
    ))

    # ── YTD headline comparison ───────────────────────────────────────────────
    h_avg = ytd.get("hist_avg_mph")
    c_avg = ytd.get("curr_avg_mph")
    h_calm = ytd.get("hist_calm_pct")
    c_calm = ytd.get("curr_calm_pct")
    ytd_months_str = ", ".join(
        ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
         "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1]
        for m in ytd.get("months", [])
    )

    headline_lines = []
    if h_avg is not None and c_avg is not None:
        delta = c_avg - h_avg
        sign = "+" if delta >= 0 else ""
        delta_color = "green" if delta >= 0 else "red"
        headline_lines.append(
            f"  Avg speed  [bold]{c_avg:.1f} mph[/bold] ({current_year} YTD)"
            f"  vs  [dim]{h_avg:.1f} mph[/dim] (hist)  "
            f"[{delta_color}]{sign}{delta:.1f} mph[/{delta_color}]"
        )
    if h_calm is not None and c_calm is not None:
        cdelta = c_calm - h_calm
        csign = "+" if cdelta >= 0 else ""
        ccol = "yellow" if abs(cdelta) > 2 else "dim"
        headline_lines.append(
            f"  Calm freq  [bold]{c_calm:.1f}%[/bold] ({current_year} YTD)"
            f"  vs  [dim]{h_calm:.1f}%[/dim] (hist)  "
            f"[{ccol}]{csign}{cdelta:.1f} pp[/{ccol}]"
        )
    if headline_lines:
        console.print(Panel(
            "\n".join(headline_lines),
            title=f"[bold yellow]YTD Snapshot ({ytd_months_str})[/bold yellow]",
            expand=False,
        ))

    # ── Annual summary table ──────────────────────────────────────────────────
    ann_table = Table(
        title="Annual Wind Summary", box=box.ROUNDED,
        show_header=True, header_style="bold cyan",
    )
    ann_table.add_column("Year", style="bold", width=9)
    ann_table.add_column("Avg (mph)", justify="right", width=10)
    ann_table.add_column("Max (mph)", justify="right", width=10)
    ann_table.add_column("Calm %", justify="right", width=9)
    ann_table.add_column("Prevail Dir", justify="center", width=12)
    ann_table.add_column("Obs", justify="right", width=8)

    for year in hist_years + [current_year]:
        a = annual.get(year)
        if not a:
            continue
        is_curr = year == current_year
        label = f"{year} *" if is_curr else str(year)
        row_style = "bold yellow" if is_curr else ""
        avg = f"{a['avg_speed_mph']:.1f}" if a["avg_speed_mph"] is not None else "—"
        mx = f"{a['max_speed_mph']:.1f}" if a["max_speed_mph"] is not None else "—"
        calm = f"{a['calm_pct']:.1f}%" if a["calm_pct"] is not None else "—"
        pdir = a["prevailing_dir"] or "—"
        obs = str(a["obs_count"])
        ann_table.add_row(label, avg, mx, calm, pdir, obs, style=row_style)

    console.print(ann_table)
    console.print("[dim]  * partial year (YTD)[/dim]\n")

    # ── Monthly comparison table ──────────────────────────────────────────────
    mon_table = Table(
        title=f"Monthly Detail: {current_year} vs Historical Avg",
        box=box.ROUNDED, header_style="bold cyan",
    )
    mon_table.add_column("Month", width=7)
    mon_table.add_column(f"{current_year}\nAvg mph", justify="right", width=10)
    mon_table.add_column("Hist\nAvg mph", justify="right", width=10)
    mon_table.add_column("Δ mph", justify="right", width=8)
    mon_table.add_column(f"{current_year}\nCalm%", justify="right", width=10)
    mon_table.add_column("Hist\nCalm%", justify="right", width=10)
    mon_table.add_column("Hist\nDir", justify="center", width=7)
    mon_table.add_column(f"{current_year}\nDir", justify="center", width=7)

    month_names = ["", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
                   "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

    for month in sorted(monthly_hist.keys()):
        hist = monthly_hist[month]
        curr = monthly_current.get(month)

        h_avg_m = hist.get("avg_speed_mph")
        c_avg_m = curr["avg_speed_mph"] if curr else None

        h_avg_str = f"{h_avg_m:.1f}" if h_avg_m is not None else "—"
        c_avg_str = f"{c_avg_m:.1f}" if c_avg_m is not None else "[dim]—[/dim]"

        if h_avg_m is not None and c_avg_m is not None:
            delta = c_avg_m - h_avg_m
            sign = "+" if delta >= 0 else ""
            col = "green" if delta >= 0 else "red"
            delta_str = f"[{col}]{sign}{delta:.1f}[/{col}]"
        else:
            delta_str = "[dim]—[/dim]"

        h_calm_m = hist.get("calm_pct")
        c_calm_m = curr["calm_pct"] if curr else None
        h_calm_str = f"{h_calm_m:.1f}%" if h_calm_m is not None else "—"
        c_calm_str = f"{c_calm_m:.1f}%" if c_calm_m is not None else "[dim]—[/dim]"

        h_dir = hist.get("prevailing_dir") or "—"
        c_dir = (curr["prevailing_dir"] or "—") if curr else "[dim]—[/dim]"

        row_style = "" if curr else "dim"
        mon_table.add_row(
            month_names[month],
            c_avg_str, h_avg_str, delta_str,
            c_calm_str, h_calm_str,
            h_dir, c_dir,
            style=row_style,
        )

    console.print(mon_table)
    console.print("[dim]  Calm = wind speed < 3 kts · Dir = prevailing direction · Hist = 5-yr avg[/dim]\n")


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
