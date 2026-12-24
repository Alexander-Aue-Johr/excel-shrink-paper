//! Keep private sheet-ID normalization visible without treating it as validation.
use anyhow::{ensure, Context, Result};
use serde_json::Value;
use std::collections::BTreeSet;

pub(super) fn validate(evidence: &Value) -> Result<()> {
    let unbound = match (evidence["version"].as_u64(), evidence["policy"].as_str()) {
        (Some(1), Some("closed-local-sheet-id-normalization-v1")) => false,
        (Some(2), Some("closed-local-sheet-id-normalization-with-unbound-veryhidden-v2")) => true,
        _ => anyhow::bail!("Unknown sheet-ID preparation policy"),
    };
    ensure!(
        unbound || evidence.get("unbound_veryhidden_indices").is_none(),
        "Version 1 cannot claim unbound sheet declarations"
    );
    ensure!(
        !unbound || evidence["status"] == "normalized_private_sheet_ids",
        "Unbound declaration evidence requires a completed private preparation"
    );
    for key in [
        "inspected_xml_parts",
        "inspected_xml_bytes",
        "local_scope_indices",
        "external_cache_indices",
        "sheet_count",
        "duplicate_ids",
        "package_parts",
        "package_uncompressed_bytes",
        "elapsed_milliseconds",
    ] {
        ensure!(
            evidence[key].as_u64().is_some(),
            "Invalid sheet-ID count: {key}"
        );
    }
    let removed = evidence["calc_chain_removed"]
        .as_bool()
        .context("Missing chain-removal state")?;
    let parts = evidence["changed_parts"]
        .as_array()
        .context("Missing changed parts")?;
    let sheets = evidence["sheets"]
        .as_array()
        .context("Missing sheet mappings")?;
    let reason = evidence["reason"]
        .as_str()
        .context("Missing preparation reason")?;
    match evidence["status"].as_str() {
        Some("normalized_private_sheet_ids") => {
            validate_transition(evidence, removed, parts, sheets, reason, unbound)?;
        }
        Some("not_applicable") | Some("rejected") => {
            ensure!(
                parts.is_empty()
                    && sheets.is_empty()
                    && !removed
                    && evidence["source_sha256"].is_null()
                    && evidence["prepared_sha256"].is_null(),
                "No-op claims a sheet-ID edit"
            );
            ensure!(
                !reason.is_empty() && reason.len() <= 4096,
                "Invalid no-op reason"
            );
            if evidence["status"] == "not_applicable" {
                ensure!(
                    reason == "unique_sheet_ids",
                    "Unknown sheet-ID no-op reason"
                );
            }
        }
        _ => anyhow::bail!("Unknown sheet-ID preparation status"),
    }
    Ok(())
}

fn validate_transition(
    e: &Value,
    removed: bool,
    parts: &[Value],
    sheets: &[Value],
    reason: &str,
    has_unbound: bool,
) -> Result<()> {
    ensure!(
        reason == "closed_sheet_id_reference_package",
        "Unqualified sheet-ID transition"
    );
    for key in ["source_sha256", "prepared_sha256", "workbook_xml_sha256"] {
        ensure!(is_sha256(&e[key]), "Invalid sheet-ID hash: {key}");
    }
    ensure!(
        e["source_sha256"] != e["prepared_sha256"],
        "Sheet-ID edit did not change package"
    );
    ensure!(
        e["sheet_count"].as_u64() == Some(sheets.len() as u64)
            && (2..=16384).contains(&sheets.len()),
        "Invalid tab count"
    );
    ensure!(
        (1..=4096).contains(&e["package_parts"].as_u64().unwrap())
            && (1..=32 * 1024 * 1024).contains(&e["inspected_xml_bytes"].as_u64().unwrap())
            && (1..=4096).contains(&e["inspected_xml_parts"].as_u64().unwrap())
            && e["package_uncompressed_bytes"].as_u64().unwrap() <= 512 * 1024 * 1024,
        "Sheet-ID inspection exceeds qualified bounds"
    );
    let expected = if removed {
        vec![
            "xl/workbook.xml",
            "xl/_rels/workbook.xml.rels",
            "[Content_Types].xml",
        ]
    } else {
        vec!["xl/workbook.xml"]
    };
    ensure!(
        parts.iter().map(Value::as_str).collect::<Vec<_>>()
            == expected.iter().map(|s| Some(*s)).collect::<Vec<_>>(),
        "Unexpected sheet-ID edit footprint"
    );
    let mut ids = BTreeSet::new();
    let mut names = BTreeSet::new();
    let mut relationships = BTreeSet::new();
    let unbound = unbound_indices(e, sheets.len(), has_unbound)?;
    for (index, sheet) in sheets.iter().enumerate() {
        let old = sheet["original_id"]
            .as_u64()
            .context("Missing original tab ID")?;
        ensure!(
            (1..=u32::MAX as u64).contains(&old)
                && sheet["replacement_id"].as_u64() == Some(index as u64 + 1),
            "Invalid tab mapping"
        );
        ids.insert(old);
        let name = sheet["name"].as_str().context("Missing tab name")?;
        let relationship = sheet["relationship_id"]
            .as_str()
            .context("Missing tab relationship")?;
        ensure!(
            !name.is_empty() && names.insert(name.to_lowercase()),
            "Ambiguous tab mapping"
        );
        ensure!(
            relationship.is_empty() == unbound.contains(&index),
            "Unbound declaration indices must exactly match empty relationships"
        );
        ensure!(
            relationship.is_empty() || relationships.insert(relationship),
            "Duplicate bound relationship"
        );
    }
    let duplicates = sheets.len() - ids.len();
    ensure!(
        duplicates > 0 && e["duplicate_ids"].as_u64() == Some(duplicates as u64),
        "Preparation has no duplicate IDs"
    );
    Ok(())
}

fn unbound_indices(e: &Value, sheet_count: usize, enabled: bool) -> Result<BTreeSet<usize>> {
    if !enabled {
        return Ok(BTreeSet::new());
    }
    let values = e["unbound_veryhidden_indices"]
        .as_array()
        .context("Missing unbound declaration indices")?;
    ensure!(
        !values.is_empty(),
        "Version 2 must identify unbound declarations"
    );
    let mut result = BTreeSet::new();
    let mut previous = None;
    for value in values {
        let index = value
            .as_u64()
            .context("Invalid unbound declaration index")?;
        ensure!(
            index < sheet_count as u64,
            "Unbound declaration index out of bounds"
        );
        ensure!(
            previous.is_none_or(|prior| index > prior),
            "Unbound indices must be sorted and unique"
        );
        previous = Some(index);
        result.insert(index as usize);
    }
    Ok(result)
}

fn is_sha256(value: &Value) -> bool {
    value.as_str().is_some_and(|text| {
        text.len() == 64
            && text
                .bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn qualified() -> Value {
        serde_json::from_str(r#"{"status": "normalized_private_sheet_ids", "reason": "closed_sheet_id_reference_package", "inspected_xml_parts": 41, "inspected_xml_bytes": 460460, "local_scope_indices": 9, "external_cache_indices": 0, "sheet_count": 7, "duplicate_ids": 2, "package_parts": 48, "elapsed_milliseconds": 49, "package_uncompressed_bytes": 481408, "calc_chain_removed": true, "source_sha256": "bdfbaa1d9df53228e183ff4c564ef1f8158b40acb540a5e4ea3031d256c08088", "prepared_sha256": "466c07e40e58c310ec9c889f03316c935801e9e3bed6908e37be790f669ac70b", "workbook_xml_sha256": "43708b8b07874226741b4594487ca0f42fab123d2574725b9bd9466f333a8aba", "sheets": [{"name": "TW Nom", "relationship_id": "rId1", "original_id": 58229, "replacement_id": 1}, {"name": "Gallup Nom", "relationship_id": "rId2", "original_id": 2, "replacement_id": 2}, {"name": "Bisti", "relationship_id": "rId3", "original_id": 1, "replacement_id": 3}, {"name": "Bloomfield", "relationship_id": "rId4", "original_id": 3, "replacement_id": 4}, {"name": "Gallup", "relationship_id": "rId5", "original_id": 3, "replacement_id": 5}, {"name": "Load & Conversion Factors", "relationship_id": "rId6", "original_id": 1916, "replacement_id": 6}, {"name": "Gallup Rebate (Orig)", "relationship_id": "rId7", "original_id": 2, "replacement_id": 7}], "changed_parts": ["xl/workbook.xml", "xl/_rels/workbook.xml.rels", "[Content_Types].xml"], "version": 1, "policy": "closed-local-sheet-id-normalization-v1"}"#).unwrap()
    }

    #[test]
    fn accepts_complete_private_transition() -> Result<()> {
        validate(&qualified())?;
        let mut no_chain = qualified();
        no_chain["calc_chain_removed"] = json!(false);
        no_chain["changed_parts"] = json!(["xl/workbook.xml"]);
        validate(&no_chain)
    }

    #[test]
    fn rejects_forged_or_inconsistent_transitions() {
        for (pointer, value) in [
            ("/version", json!(true)),
            ("/sheet_count", json!(true)),
            ("/duplicate_ids", json!(0)),
            ("/sheets/1/replacement_id", json!(1)),
            ("/sheets/1/name", json!("TW Nom")),
            ("/sheets/1/relationship_id", json!("rId1")),
            ("/sheets/0/original_id", json!(0)),
            ("/source_sha256", json!("bogus")),
            ("/calc_chain_removed", json!(0)),
            ("/changed_parts", json!(["xl/workbook.xml"])),
            ("/inspected_xml_bytes", json!(33554433)),
            ("/package_parts", json!(4097)),
        ] {
            let mut value_evidence = qualified();
            *value_evidence.pointer_mut(pointer).unwrap() = value;
            assert!(validate(&value_evidence).is_err(), "{pointer}");
        }
    }

    #[test]
    fn no_op_cannot_claim_mutation() -> Result<()> {
        let mut evidence = qualified();
        evidence["status"] = json!("not_applicable");
        evidence["reason"] = json!("unique_sheet_ids");
        evidence["sheets"] = json!([]);
        evidence["changed_parts"] = json!([]);
        evidence["calc_chain_removed"] = json!(false);
        evidence["source_sha256"] = Value::Null;
        evidence["prepared_sha256"] = Value::Null;
        validate(&evidence)?;
        evidence["changed_parts"] = json!(["xl/workbook.xml"]);
        assert!(validate(&evidence).is_err());
        Ok(())
    }

    fn with_unbound_declarations() -> Value {
        let mut evidence = qualified();
        evidence["version"] = json!(2);
        evidence["policy"] =
            json!("closed-local-sheet-id-normalization-with-unbound-veryhidden-v2");
        evidence["sheets"][5]["relationship_id"] = json!("");
        evidence["sheets"][6]["relationship_id"] = json!("");
        evidence["unbound_veryhidden_indices"] = json!([5, 6]);
        evidence
    }

    #[test]
    fn accepts_explicit_unbound_declarations_without_claiming_native_materialization() -> Result<()>
    {
        validate(&with_unbound_declarations())
    }

    #[test]
    fn rejects_inconsistent_unbound_declaration_indices() {
        for indices in [
            json!([]),
            json!([5]),
            json!([4, 5, 6]),
            json!([6, 5]),
            json!([5, 5, 6]),
            json!([5, 7]),
            json!([5, true]),
            json!([5, "6"]),
            json!(null),
        ] {
            let mut evidence = with_unbound_declarations();
            evidence["unbound_veryhidden_indices"] = indices;
            assert!(validate(&evidence).is_err());
        }
        let mut missing = with_unbound_declarations();
        missing
            .as_object_mut()
            .unwrap()
            .remove("unbound_veryhidden_indices");
        assert!(validate(&missing).is_err());
    }

    #[test]
    fn rejects_version_confusion_and_unbound_no_ops() {
        let mut evidence = with_unbound_declarations();
        evidence["version"] = json!(1);
        evidence["policy"] = json!("closed-local-sheet-id-normalization-v1");
        assert!(validate(&evidence).is_err());
        evidence
            .as_object_mut()
            .unwrap()
            .remove("unbound_veryhidden_indices");
        assert!(validate(&evidence).is_err());

        let mut evidence = with_unbound_declarations();
        evidence["status"] = json!("not_applicable");
        assert!(validate(&evidence).is_err());
        evidence["status"] = json!("rejected");
        assert!(validate(&evidence).is_err());

        let mut evidence = with_unbound_declarations();
        evidence["sheets"][1]["relationship_id"] = json!("rId1");
        assert!(validate(&evidence).is_err());
    }
}
