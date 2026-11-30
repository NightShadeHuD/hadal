//! The BEACON panel: power source details.

use hadal_core::content::ids::PowerSourceId;
use ratatui::Frame;
use ratatui::layout::{Constraint, Layout, Rect};
use ratatui::style::{Modifier, Style};
use ratatui::text::{Line, Span};
use ratatui::widgets::Paragraph;

use super::titled_frame;
use crate::glyphs;
use crate::render::{HitMap, UiState, amount, count};
use crate::theme::Palette;

type P = Palette;

fn dim(p: P) -> Style {
    Style::new().fg(p.dim)
}
fn text(p: P) -> Style {
    Style::new().fg(p.text)
}
fn accent(p: P) -> Style {
    Style::new().fg(p.accent)
}

/// Draw the BEACON power sources panel.
pub fn render(frame: &mut Frame, ui: &UiState<'_>) -> HitMap {
    let p = ui.palette;
    let g = glyphs::set(ui.ascii);
    let area = frame.area();

    let left = Line::from(vec![
        Span::styled(
            " BEACON",
            Style::new().fg(p.accent).add_modifier(Modifier::BOLD),
        ),
        Span::styled(format!(" {}{} ", g.h_line, g.h_line), dim(p)),
        Span::styled("POWER SOURCES", text(p)),
    ]);
    let right = Line::from(vec![
        Span::styled(
            format!("SUPPLY {} kW", count(ui.view.power_supply_kw() as u32)),
            text(p),
        ),
        Span::styled("  ", dim(p)),
        Span::styled(
            format!("DRAW {} kW", count(ui.view.power_draw_kw() as u32)),
            accent(p),
        ),
    ]);

    let block = titled_frame(ui.ascii, &p, left, right);
    let inner = block.inner(area);
    frame.render_widget(block, area);
    if inner.width < 10 || inner.height < 4 {
        return HitMap::default();
    }

    // Content area: power supply/draw row + 4 power source rows.
    let rows = Layout::vertical([
        Constraint::Length(1), // supply/draw summary
        Constraint::Length(1), // header
        Constraint::Length(4), // 4 power sources
    ])
    .areas::<3>(inner);

    // Supply/draw summary.
    let fraction = ui.view.power_fraction();
    let pct = (fraction * 100.0).floor() as u32;
    let summary = if pct >= 100 {
        format!("  POWER: {}%", pct)
    } else {
        format!("  POWER: {}% SHORT", pct)
    };
    frame.render_widget(
        Paragraph::new(Line::from(Span::styled(
            summary,
            if fraction >= 1.0 { accent(p) } else { text(p) },
        ))),
        rows[0],
    );

    // Header row.
    let header = format!(
        "{:<12} {:>6} {:>12} {:>10} {:>8}",
        "SOURCE", "OWN", "COST", "SUPPLY", "STATUS"
    );
    frame.render_widget(
        Paragraph::new(Line::from(Span::styled(header, dim(p)))),
        rows[1],
    );

    // Power source rows.
    for (i, id) in PowerSourceId::ALL.iter().enumerate() {
        let y = rows[2].y.saturating_add(i as u16);
        if y >= rows[2].y.saturating_add(4) {
            break;
        }
        let owned = ui.view.power_source_owned(*id);
        let unlocked = ui.view.power_source_unlocked(*id);
        let cost = ui.view.power_source_cost(*id);
        let def = hadal_core::content::tables::power_source_def(*id);
        let supply_kw = def.base_kw * owned as f64;
        let affordable = ui.view.power_source_affordable(*id);

        let name = match *id {
            hadal_core::content::ids::PowerSourceId::SolarWing => "Solar Wing",
            hadal_core::content::ids::PowerSourceId::FuelCell => "Fuel Cell",
            hadal_core::content::ids::PowerSourceId::FusionTorus => "Fusion Torus",
            hadal_core::content::ids::PowerSourceId::ZeroPointTap => "Zero-Point Tap",
        };
        let status = if unlocked {
            if affordable {
                "AFFORD".to_owned()
            } else {
                "OWNED".to_owned()
            }
        } else {
            "LOCKED".to_owned()
        };

        let line = format!(
            "{:<12} {:>6} {:>12} {:>9} kW {:>8}",
            name,
            count(owned),
            if unlocked {
                amount(cost)
            } else {
                "—".to_owned()
            },
            if supply_kw > 0.0 {
                format!("{supply_kw:.0}")
            } else {
                "—".to_owned()
            },
            status,
        );
        let style = if unlocked { text(p) } else { dim(p) };
        frame.render_widget(
            Paragraph::new(Line::from(Span::styled(line, style))),
            Rect::new(rows[2].x, y, rows[2].width, 1),
        );
    }

    HitMap::default()
}
