"""Qualify ZIP-payload reuse while preserving the original native observation identity."""
import collections
import gzip
import hashlib
import importlib.util
import json
import os
import time
from pathlib import Path
from producer_revision_evidence import digest, load_closed_audit, verify_current_files, verify_revision_binding

BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')
INVENTORY = BASE / 'all-corpus-validation-inventory-font-preservation-v64-staged-20261201.jsonl.gz'
OUTPUT = BASE / 'qualified-datagov-producer-payload-reuse-v64-20261201.jsonl.gz'
STATE = BASE / 'qualified-datagov-producer-payload-reuse-v64-20261201-state.json'
assert not OUTPUT.exists()


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, BASE / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


coverage = load_module('coverage', 'build-coverage-matrix-20261201.py')
archive = load_module('archive', 'qualify-archive-evidence-20261201.py')
source_bindings = []
base_records = collections.defaultdict(list)
for name in ['qualified-native-receipts-20261201.jsonl.gz', 'qualified-recent-native-20261201.jsonl.gz']:
    path = BASE / name
    raw = path.read_bytes()
    records = [json.loads(line) for line in gzip.decompress(raw).splitlines()]
    source_bindings.append(dict(path=str(path), sha256=hashlib.sha256(raw).hexdigest()))
    for record in records:
        if record.get('status') == 'input_and_bundle_verified' and record.get('bundle_sha256'):
            base_records[(record['corpus'], record['name'], record['candidate_sha256'])].append(record)
with gzip.open(INVENTORY, 'rt', encoding='utf-8') as stream:
    rows = list(map(json.loads, stream))
inventory_sha256 = digest(INVENTORY)
counts = collections.Counter()
audits = {}
started = time.time()
verified = []


def publish(status, **extra):
    value = dict(status=status, controller_pid=os.getpid(), started=started, updated=time.time(),
                 counts=dict(counts), verified=len(verified), **extra)
    pending = STATE.with_suffix('.pending')
    pending.write_text(json.dumps(value, indent=2))
    for attempt in range(20):
        try:
            pending.replace(STATE)
            return
        except PermissionError:
            time.sleep(0.1 * (attempt + 1))
    raise RuntimeError('Cannot publish producer reuse qualification state')


with gzip.open(OUTPUT.with_suffix('.pending'), 'wt', encoding='utf-8') as target:
    for row in rows:
        if row['corpus'] != 'datagov':
            continue
        lineage = row.get('producer_revision_lineage')
        if not lineage or lineage['exact_candidate_bytes_identical'] or not lineage['zip_part_payloads_identical']:
            continue
        corpus = row['corpus']
        if corpus not in audits:
            audits[corpus] = load_closed_audit(lineage['closed_audit'])
        if not verify_revision_binding(row, audits[corpus][row['name']]):
            raise ValueError('Changed output entered payload-only reuse qualification')
        candidates = base_records.get((corpus, row['name'], row['prior_sheetshrink_sha256']), [])
        compatible = [record for record in candidates if coverage.current_native_method(record)]
        if not compatible:
            counts['no_qualified_current_native_base'] += 1
            continue
        verify_current_files(row)
        seen = set()
        for record in compatible:
            key = (record['receipt_sha256'], record['report_sha256'], record['bundle_sha256'])
            if key in seen:
                continue
            seen.add(key)
            if record['original_sha256'] != row['original_sha256']:
                raise ValueError('Native base belongs to a different original')
            report_path = Path(record['report'])
            if digest(report_path.parent / 'bundle.json') != record['bundle_sha256']:
                raise ValueError('Native base bundle changed')
            report, missing = archive.verify_bundle(report_path)
            if missing:
                counts['base_xml_artifacts_not_complete'] += 1
                continue
            certificate = dict(status='producer_payload_identity_and_native_base_verified', version=1,
                verified_at=time.time(), corpus=corpus, name=row['name'],
                original_sha256=row['original_sha256'], current_candidate_sha256=row['sheetshrink_sha256'],
                observed_candidate_sha256=record['candidate_sha256'],
                inventory=str(INVENTORY), inventory_sha256=inventory_sha256,
                lineage=lineage, base_record=record,
                current_files_freshly_hashed=True, native_bundle_files_freshly_hashed=True,
                sheet_observations=coverage.sheet_observations(report), researcher_reviewed=False,
                scope='Native observations remain bound to the observed prior candidate. Current candidate reuse is justified solely by verified identical ZIP part payloads; container bytes differ. No new native execution or pixel comparison.')
            target.write(json.dumps(certificate, ensure_ascii=False) + '\n')
            verified.append((corpus, row['name']))
            counts['qualified_native_base_certificates'] += 1
        publish('running', current=row['name'])
OUTPUT.with_suffix('.pending').replace(OUTPUT)
if digest(INVENTORY) != inventory_sha256:
    raise ValueError('Frozen inventory changed during reuse qualification')
publish('closed', output=str(OUTPUT), output_sha256=digest(OUTPUT), distinct_workbooks=len(set(verified)),
        inventory_sha256=digest(INVENTORY), base_sources=source_bindings,
        helper_sha256=digest(BASE / 'producer_revision_evidence.py'),
        scope='Producer-revision certificates only; no active cohort, raw native report, or Atlas was rewritten.')
print(STATE.read_text(), flush=True)
