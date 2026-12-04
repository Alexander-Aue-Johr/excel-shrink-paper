"""Verify shipped native evidence without the original drive layout or a running Excel."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).parent
sys.path.insert(0,str(ROOT/'code'))
from column_native_method_gate import matches_column_native_method
from inactive_error_cf_native_method_gate import matches_inactive_error_cf_native_method


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def local(relative):
    path=(ROOT/relative).resolve()
    if not path.is_relative_to(ROOT.resolve()):raise ValueError('Packet path escapes root')
    return path


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--pixels',action='store_true');args=parser.parse_args()
    manifest=json.loads((ROOT/'manifest.json').read_bytes())
    for name,item in manifest['files'].items():
        path=local(name);assert path.stat().st_size==item['bytes'] and digest(path)==item['sha256'],name
    fingerprints={}
    if args.pixels:
        from PIL import Image
        def pixels(path):
            if path not in fingerprints:
                with Image.open(path) as image:
                    image=image.convert('RGBA');fingerprints[path]=(image.size,hashlib.sha256(image.tobytes()).hexdigest())
            return fingerprints[path]
    image_pairs=0;counts={}
    for case in json.loads((ROOT/'cases.json').read_bytes()):
        receipt=json.loads(local(case['receipt']).read_bytes());report_path=local(case['report']);report=json.loads(report_path.read_bytes());bundle=json.loads((report_path.parent/'bundle.json').read_bytes())
        assert digest(report_path)==bundle['report']['sha256']
        for group in ['images','artifacts']:
            for name,item in bundle[group].items():
                path=(report_path.parent/name).resolve();assert path.is_relative_to(report_path.parent.resolve());assert path.stat().st_size==item['bytes'] and digest(path)==item['sha256']
        for side in ['original','sheetshrink']:assert digest(local(case['inputs'][side]))==receipt[side+'_sha256']
        record=dict(status='input_and_bundle_verified',capture_policy=report['capture_policy'],original_sha256=receipt['original_sha256'],candidate_sha256=receipt['sheetshrink_sha256'],rebuilt_comparison_present=True)
        gate=matches_column_native_method if case['label']=='baseline' else matches_inactive_error_cf_native_method
        assert gate(record,receipt,report,binary_sha256=case['binary_sha256'],capture_policy='targeted-content-grid-v71')
        assert (receipt['differences']==0)==(case['expected']=='no_differences')
        counts[case['label']]=dict(seconds=receipt['finished']-receipt['started'],captures=receipt['capture_counts'],different_regions=receipt['differences'])
        if args.pixels:
            for comparison in report['comparisons']:
                for finding in comparison['findings']:
                    if not finding['pixels_compared']:continue
                    left=(report_path.parent/finding['left_png']).resolve();right=(report_path.parent/finding['right_png']).resolve();assert left.is_relative_to(ROOT.resolve()) and right.is_relative_to(ROOT.resolve())
                    assert (pixels(left)!=pixels(right))==finding['pixels_differ']
                    image_pairs+=1
    failed=json.loads((ROOT/'failed-compile/conditional-formatting-receipt.json').read_bytes());assert failed['returncode']==101 and failed['job_counters']['active_processes']==0
    assert len(counts)==6
    print(json.dumps(dict(status='packet_integrity_and_native_evidence_verified',manifest_files=len(manifest['files']),decoded_pairs=image_pairs if args.pixels else None,unique_decoded_images=len(fingerprints),cases=counts)))


if __name__=='__main__':main()
