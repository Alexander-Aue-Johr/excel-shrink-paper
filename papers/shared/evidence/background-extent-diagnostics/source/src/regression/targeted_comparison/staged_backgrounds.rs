//! Describe observed background patterns separately from scientific verdicts.
use super::{Geometry, VisualFinding, Workflow};
use crate::regression::targeted_comparison::image_comparison::{
    ImageComparisons, UniformBackgroundExtent,
};
use anyhow::Result;
use serde_json::json;

const MAX_EXAMINED_REGIONS: usize = 1024;

impl Workflow<'_, '_> {
    /// Fingerprints already cached during comparison supply this optional hint.
    /// Errors remain explicit; neither a hint nor its absence revises a verdict.
    pub(super) fn record_background_extent_diagnostics(&mut self) {
        let mut regions = Vec::new();
        let mut errors = Vec::new();
        let mut examined = 0;
        let mut omitted = 0;
        for (pair_index, pair) in self.comparison.report.comparisons.iter().enumerate() {
            for (finding_index, finding) in pair.findings.iter().enumerate() {
                if !finding.geometry_differs || !finding.pixels_compared {
                    continue;
                }
                if examined >= MAX_EXAMINED_REGIONS {
                    omitted += 1;
                    continue;
                }
                examined += 1;
                match describe(finding, &mut self.comparison.image_comparisons) {
                    Ok(Some(images)) => regions.push(json!({
                        "pair_index": pair_index,
                        "finding_index": finding_index,
                        "kind": "findings",
                        "sheet": finding.sheet,
                        "range": finding.cell,
                        "diagnosis": extent_diagnosis(images),
                    })),
                    Ok(None) => {}
                    Err(error) => errors.push(json!({
                        "pair_index": pair_index,
                        "finding_index": finding_index,
                        "error": format!("{error:#}"),
                    })),
                }
            }
        }
        self.comparison.report.background_extent_diagnostics = json!({
            "version": 1,
            "regions": regions,
            "examined_regions": examined,
            "omitted_regions": omitted,
            "errors": errors,
            "note": "Observed image fact only: equal horizontal profiles repeat below a shared opaque white top scanline. This may indicate background extent or line continuation; object semantics and unobserved areas remain unproved. Pixel/geometry verdicts and capture coverage are unchanged.",
        });
    }
}

fn extent_diagnosis(images: UniformBackgroundExtent) -> serde_json::Value {
    // Packaging reserves "images" for a map of image file references.
    // Numeric dimensions must use a distinct field throughout the report.
    json!({
        "kind": "uniform_vertical_profile",
        "image_dimensions": images,
        "review_status": "visual_review_required",
        "exclusive_cause_proven": false,
    })
}

fn describe(
    finding: &VisualFinding,
    comparisons: &mut ImageComparisons,
) -> Result<Option<UniformBackgroundExtent>> {
    // Expanded context has its own evidence. A uniform primary window cannot
    // classify changes recorded outside that window.
    if !finding.capture_context_checks.is_empty() {
        return Ok(None);
    }
    let left: Geometry = serde_json::from_value(finding.left_geometry.clone())?;
    let right: Geometry = serde_json::from_value(finding.right_geometry.clone())?;
    let left = left.validate()?;
    let right = right.validate()?;
    if left.empty() || right.empty() || left.left != right.left || left.width != right.width {
        return Ok(None);
    }
    if left.top == right.top && left.height == right.height {
        return Ok(None);
    }
    match (&finding.left_png, &finding.right_png) {
        (Some(left), Some(right)) => comparisons.uniform_background_extent(left, right),
        _ => Ok(None),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::regression::targeted_comparison::capture_context::{Check, Proof};
    use std::{fs, path::PathBuf};

    fn finding(left: PathBuf, right: PathBuf) -> VisualFinding {
        VisualFinding {
            sheet: "Data".into(),
            cell: "A1:B9".into(),
            pixels_differ: true,
            geometry_differs: true,
            blank_margin_ignored: false,
            capture_extent_ignored: false,
            empty_geometry_ignored: false,
            pixels_compared: true,
            rendering_differs: false,
            left_rendering: "captured",
            right_rendering: "captured",
            left_geometry: json!({"left":0,"top":20,"width":6,"height":4.5}),
            right_geometry: json!({"left":0,"top":20,"width":6,"height":6.75}),
            left_png: Some(left),
            right_png: Some(right),
            capture_context_checks: Vec::new(),
        }
    }

    #[test]
    fn generated_extent_diagnosis_survives_complete_evidence_packaging() -> Result<()> {
        let root = crate::regression::artifact_cache::unique_path(
            &std::env::temp_dir(), "background-diagnosis-package",
        )?;
        let raw = root.join("raw");
        fs::create_dir_all(&raw)?;
        let left = raw.join("left.png");
        let right = raw.join("right.png");
        for (path, height) in [(&left, 6), (&right, 9)] {
            image::RgbaImage::from_fn(8, height, |_, y| {
                image::Rgba(if y == 0 { [255; 4] } else { [89, 89, 89, 255] })
            }).save(path)?;
        }
        let capture = finding(left.clone(), right.clone());
        let images = describe(&capture, &mut ImageComparisons::default())?
            .expect("Fixture has a repeated vertical profile");
        let report = json!({
            "status": "completed_with_limitations",
            "comparisons": [{"findings": [capture], "charts": []}],
            "background_extent_diagnostics": {"version": 1, "regions": [{
                "pair_index": 0, "finding_index": 0, "kind": "findings",
                "sheet": "Data", "range": "A1:B9", "diagnosis": extent_diagnosis(images),
            }]},
        });
        fs::write(raw.join("report.json"), serde_json::to_vec(&report)?)?;
        let retained = root.join("retained");
        let package = crate::validation_report::package_comparison(&raw, &retained)?;
        crate::validation_report::verify_comparison(&retained)?;
        let report: serde_json::Value = serde_json::from_slice(&fs::read(package.report_path)?)?;
        assert_eq!(report["portable_report"]["different_regions"], 1);
        assert_eq!(report["comparisons"][0]["findings"][0]["pixels_differ"], true);
        let diagnosis = &report["background_extent_diagnostics"]["regions"][0]["diagnosis"];
        assert_eq!(diagnosis["image_dimensions"]["image_width"], 8);
        assert!(diagnosis.get("images").is_none());
        assert_eq!(diagnosis["exclusive_cause_proven"], false);
        fs::remove_dir_all(root)?;
        Ok(())
    }

    #[test]
    fn hint_requires_vertical_only_geometry_and_never_classifies_expanded_context() -> Result<()> {
        let directory = crate::regression::artifact_cache::unique_path(
            &std::env::temp_dir(),
            "background-geometry",
        )?;
        fs::create_dir_all(&directory)?;
        let left = directory.join("left.png");
        let right = directory.join("right.png");
        for (path, height) in [(&left, 6), (&right, 9)] {
            image::RgbaImage::from_fn(8, height, |_, y| {
                image::Rgba(if y == 0 { [255; 4] } else { [89, 89, 89, 255] })
            })
            .save(path)?;
        }
        let mut comparisons = ImageComparisons::default();
        let mut capture = finding(left.clone(), right.clone());
        assert!(describe(&capture, &mut comparisons)?.is_some());
        assert!(capture.geometry_differs && capture.pixels_differ);
        for geometry in [
            json!({"left":1,"top":20,"width":6,"height":6.75}),
            json!({"left":0,"top":20,"width":7,"height":6.75}),
            json!({"left":0,"top":20,"width":6,"height":4.5}),
        ] {
            capture.right_geometry = geometry;
            assert!(describe(&capture, &mut comparisons)?.is_none());
        }
        capture.right_geometry = json!({"left":0,"top":20,"width":6,"height":6.75});
        capture.capture_context_checks.push(Check {
            expanded_range: "A1:C9".into(),
            outcome: "expanded_pixels_differ",
            left_png: left,
            right_png: right,
            left_geometry: capture.left_geometry.clone(),
            right_geometry: capture.right_geometry.clone(),
            proof: Proof {
                same_measured_origin: true,
                expanded_common_contains_originals: true,
                original_images_exact_prefixes: [true; 2],
                expanded_common_pixels_equal: false,
                exterior_nonblank_pixels: [20, 0],
            },
        });
        assert!(describe(&capture, &mut comparisons)?.is_none());
        fs::remove_dir_all(directory)?;
        Ok(())
    }
}
