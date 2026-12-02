//! Empty-row-tail counterexamples independent of workbook-specific names.
use super::super::content_bounds::Rectangle;
use super::VisualBounds;
use crate::regression::xml_views::Reader;
use anyhow::{Context, Result};
use excel_shrink_core::models::Xf;
use std::collections::BTreeSet;

fn bounds_for(row: &str, columns: &str, finite: Rectangle, allowed: bool) -> Result<(bool, u32)> {
    // Test styles preserve every non-font identity while varying the row font.
    let styles = [
        Xf::default(),
        Xf {
            fill_id: Some(2),
            has_visible_fill: true,
            apply_fill: true,
            non_font_style_id: Some(7),
            ..Default::default()
        },
        Xf {
            font_id: Some(23),
            fill_id: Some(2),
            has_visible_fill: true,
            apply_fill: true,
            non_font_style_id: Some(7),
            ..Default::default()
        },
        Xf {
            fill_id: Some(3),
            has_visible_fill: true,
            apply_fill: true,
            non_font_style_id: Some(8),
            ..Default::default()
        },
        Xf {
            fill_id: Some(2),
            has_visible_fill: true,
            has_visible_border: true,
            apply_fill: true,
            non_font_style_id: Some(9),
            ..Default::default()
        },
    ];
    let xml = format!(
        r#"<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac" xmlns:x="urn:untrusted"><sheetFormatPr defaultRowHeight="12.75" x14ac:dyDescent="0.2"/><cols>{columns}</cols><sheetData>{row}</sheetData></worksheet>"#
    );
    let mut bounds = VisualBounds::new(&styles);
    bounds.set_solid_empty_style_identities(
        &styles
            .iter()
            .map(|style| style.non_font_style_id)
            .collect::<Vec<_>>(),
    );
    let mut reader = Reader::<32>::new(xml.as_bytes())?;
    while let Some(tag) = reader.next()? {
        bounds.observe_defaults(tag)?;
        bounds.observe_row_structure(tag);
        bounds.observe(tag)?;
    }
    let fills = BTreeSet::from([2, 3]);
    if !bounds.finish_background_bands(&fills, finite, allowed) {
        bounds.finish_columns(&fills, finite, false);
    }
    Ok((
        bounds.solid_empty_row_tail_excluded,
        bounds.bounds.context("Expected bounds")?.bottom,
    ))
}

const COLUMNS: &str = r#"<col min="1" max="16384" style="1"/>"#;

#[test]
fn solid_background_auto_height_tail_requires_no_child_cells() -> Result<()> {
    for child in [
        "",
        r#"<c r="A137" s="2"/>"#,
        r#"<c r="A137"><v/></c>"#,
        r#"<c r="A137"><f>ROW()</f><v>137</v></c>"#,
        r#"<c r="A137" t="inlineStr"><is><t>Text</t></is></c>"#,
        "<extLst/>",
    ] {
        let row = format!(
            r#"<row r="137" s="2" customFormat="1" ht="13.5" x14ac:dyDescent="0.2">{child}</row>"#
        );
        let (excluded, bottom) = bounds_for(&row, COLUMNS, Rectangle::parse("A1:C3")?, true)?;
        assert_eq!(excluded, child.is_empty(), "{child}");
        assert_eq!(bottom < 137, child.is_empty(), "{child}");
    }
    Ok(())
}

#[test]
fn empty_solid_tail_rejects_fixed_height_unknown_metadata_and_paint_changes() -> Result<()> {
    for attributes in [
        r#"s="2" customFormat="1" ht="13.5" customHeight="1""#,
        r#"s="2" ht="NaN""#,
        r#"s="2" ht="0""#,
        r#"s="2" ht="410""#,
        r#"s="2" ht="13.5" hidden="0""#,
        r#"s="2" outlineLevel="1""#,
        r#"s="2" unknown="1""#,
        r#"s="2" x14ac:dyDescent="0.25""#,
        r#"s="3" ht="13.5""#,
        r#"s="4" ht="13.5""#,
    ] {
        let row = format!(r#"<row r="137" {attributes}/>"#);
        let (excluded, bottom) = bounds_for(&row, COLUMNS, Rectangle::parse("A1:C3")?, true)?;
        assert!(!excluded, "{attributes}");
        assert!(bottom >= 137, "{attributes}");
    }
    Ok(())
}

#[test]
fn empty_solid_tail_needs_complete_columns_and_admitted_background() -> Result<()> {
    let row = r#"<row r="137" s="2" customFormat="1" ht="13.5"/>"#;
    for (columns, allowed, expected) in [
        (COLUMNS, true, true),
        (COLUMNS, false, false),
        (r#"<col min="1" max="16383" style="1"/>"#, true, false),
        (r#"<col min="1" max="16384" style="3"/>"#, true, false),
    ] {
        let (excluded, bottom) = bounds_for(row, columns, Rectangle::parse("A1:C3")?, allowed)?;
        assert_eq!(excluded, expected);
        assert_eq!(bottom < 137, expected);
    }
    Ok(())
}

#[test]
fn downstream_content_or_dependency_extent_keeps_the_changed_row_in_bounds() -> Result<()> {
    let row = r#"<row r="137" s="2" customFormat="1" ht="13.5"/>"#;
    let (excluded, bottom) = bounds_for(row, COLUMNS, Rectangle::parse("A1:H160")?, true)?;
    assert!(!excluded);
    assert_eq!(bottom, 160);
    Ok(())
}

#[test]
fn actual_style_parser_keeps_font_independent_and_blank_row_identities_separate() -> Result<()> {
    let bytes = include_bytes!("fixtures/solid-empty-tail-styles.xml");
    let styles = super::super::style_identity::blank_row_visual_styles(bytes)?;
    assert_ne!(styles[1].non_font_style_id, styles[2].non_font_style_id);
    let identities = super::super::style_identity::StyleIdentity::read(bytes)?;
    assert_eq!(
        identities.solid_empty_style_identities[1],
        identities.solid_empty_style_identities[2]
    );
    let xml = br#"<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><cols><col min="1" max="16384" style="1"/></cols><sheetData><row r="137" s="2" customFormat="1" ht="13.5"/></sheetData></worksheet>"#;
    let mut bounds = VisualBounds::new(&styles);
    bounds.set_solid_empty_style_identities(&identities.solid_empty_style_identities);
    let mut reader = Reader::<32>::new(xml)?;
    while let Some(tag) = reader.next()? {
        bounds.observe_defaults(tag)?;
        bounds.observe_row_structure(tag);
        bounds.observe(tag)?;
    }
    assert!(bounds.finish_background_bands(&BTreeSet::from([2]), Rectangle::parse("A1:C3")?, true));
    assert!(bounds.solid_empty_row_tail_excluded);
    assert_eq!(
        bounds.bounds.context("Expected finite background")?.bottom,
        3
    );
    Ok(())
}

#[test]
fn a_foreign_row_element_cannot_qualify_from_its_local_name() -> Result<()> {
    let row = r#"<x:row r="137" s="2" customFormat="1" ht="13.5"/>"#;
    let (excluded, bottom) = bounds_for(row, COLUMNS, Rectangle::parse("A1:C3")?, true)?;
    assert!(!excluded);
    assert!(bottom >= 137);
    Ok(())
}

#[test]
fn default_hidden_rows_keep_visible_empty_header_frontiers() -> Result<()> {
    let bytes = include_bytes!("fixtures/solid-empty-tail-styles.xml");
    let styles = super::super::style_identity::blank_row_visual_styles(bytes)?;
    let identities = super::super::style_identity::StyleIdentity::read(bytes)?;
    for (default_hidden, columns, row, expected_tail_exclusion) in [
        ("1", "", r#"<row r="137"/>"#, false),
        (
            "true",
            COLUMNS,
            r#"<row r="137" s="2" customFormat="1" ht="13.5"/>"#,
            false,
        ),
        (
            "0",
            COLUMNS,
            r#"<row r="137" s="2" customFormat="1" ht="13.5"/>"#,
            true,
        ),
        (
            "false",
            COLUMNS,
            r#"<row r="137" s="2" customFormat="1" ht="13.5"/>"#,
            true,
        ),
    ] {
        let xml = format!(
            r#"<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetFormatPr defaultRowHeight="12.75" zeroHeight="{default_hidden}"/><cols>{columns}</cols><sheetData>{row}</sheetData></worksheet>"#
        );
        let mut bounds = VisualBounds::new(&styles);
        bounds.set_solid_empty_style_identities(&identities.solid_empty_style_identities);
        let mut reader = Reader::<32>::new(xml.as_bytes())?;
        while let Some(tag) = reader.next()? {
            bounds.observe_defaults(tag)?;
            bounds.observe_row_structure(tag);
            bounds.observe(tag)?;
        }
        let fills = BTreeSet::from([2]);
        let finite = Rectangle::parse("A1:C3")?;
        if !bounds.finish_background_bands(&fills, finite, true) {
            bounds.finish_columns(&fills, finite, false);
        }
        assert_eq!(
            bounds.solid_empty_row_tail_excluded,
            expected_tail_exclusion
        );
        let bottom = bounds.bounds.context("Expected visible frontier")?.bottom;
        if expected_tail_exclusion {
            assert_eq!(bottom, 3);
        } else {
            assert!(bottom >= 137, "{default_hidden}: {row}");
        }
    }
    Ok(())
}
