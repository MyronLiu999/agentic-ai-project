"""Prepare a fresh blind A5 packet from historical records, without model calls."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import json
from pathlib import Path
import random
import shutil
import subprocess
import tempfile

import yaml

from eval.evidence import evidence_digest, evidence_v2, read_trace, timeline
from eval.judge import _digest, content_digest, judge_version, output_digest
from eval.manifest import load_manifest
from harness import ROOT

SPLITS = ['examples']*2 + ['tuning']*2 + ['test']*8


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def task_at_revision(root, row):
    task_file = row['task_file'].replace(chr(92), '/')
    return subprocess.run(['git', 'show', f"{row['commit']}:{task_file}"], cwd=root,
                          check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout


def read_source(path, root):
    root, path = Path(root).resolve(), Path(path).resolve()
    if not path.is_relative_to(root/'results'):
        raise ValueError('record must remain inside results/')
    raw = path.read_bytes(); row = json.loads(raw)
    task = (root/row['task_file'].replace(chr(92), '/')).resolve(); trace = (root/row['trace'].replace(chr(92), '/')).resolve()
    if not task.is_relative_to(root/'tasks') or not trace.is_relative_to(root/'results'):
        raise ValueError('sources must remain inside tasks/ and results/')
    task_raw, trace_raw = task.read_bytes(), trace.read_bytes()
    if task_at_revision(root, row) != task_raw:
        raise ValueError('task differs from the recorded revision')
    task_data = yaml.safe_load(task_raw)
    if task_data.get('id') != row['task']:
        raise ValueError('task ID differs from record')
    row['_trace'] = read_trace(trace_raw); timeline(row)
    sample = {'run_id':row['run_id'], 'record':path.relative_to(root).as_posix(), 'record_sha256':sha(raw),
              'task_file':task.relative_to(root).as_posix(), 'task_sha256':sha(task_raw),
              'trace':trace.relative_to(root).as_posix(), 'trace_sha256':sha(trace_raw),
              'source_commit':row['commit'], 'source_dirty':row['dirty'],
              'task_matches_recorded_revision':True, 'output_sha256':output_digest(row),
              'content_sha256':content_digest(row), 'evidence_sha256':evidence_digest(row)}
    entry = {'id':row['task'], 'file':sample['task_file'], 'judge_required':True}
    return row, sample, evidence_v2(row, task_data, entry)


def exclusions(root, records):
    """Read identities only, never previous decisions or reasons."""
    ids, hashes, contents, files = set(), set(), set(), []
    for path in sorted((root/'eval/labels').glob('**/samples.json')):
        metadata = json.loads(path.read_text()); files.append(path.relative_to(root).as_posix())
        for sample in metadata.get('samples', []):
            ids.add(sample['run_id'])
            if sample.get('output_sha256'): hashes.add(sample['output_sha256'])
            if sample.get('content_sha256'): contents.add(sample['content_sha256'])
    pack = root/'eval/labels/pack/pack.json'
    if pack.exists():
        files.append(pack.relative_to(root).as_posix())
        for split in json.loads(pack.read_text())['splits'].values(): ids.update(split)
    for path in sorted((root/'eval/labels').glob('labels-*.json')):
        files.append(path.relative_to(root).as_posix())
        for label in json.loads(path.read_text()): ids.add(label['run_id'])
    # Exclude individual case studies/development annotations by identity alone.
    # Bulk retrospective inventories cover the whole corpus; disclose that limit.
    for relative in ['docs/final-failure-analysis.md', 'docs/milestones/M2.md',
                     'experiments/evidence/semantic_annotations.json',
                     'eval/labels/evidence-development.json', 'eval/labels/checkout-development.json']:
        path = root/relative
        if not path.exists(): continue
        content = path.read_text(encoding='utf-8')
        if relative == 'docs/final-failure-analysis.md':
            marker = '## Representative cases'
            content = content.split(marker,1)[1].split('\n## ',1)[0] if marker in content else ''
        files.append(relative)
        import re
        ids.update(r['run_id'] for r in records
                   if re.search(r'(?<![\w-])'+re.escape(r['run_id'])+r'(?![\w-])', content))
    for row in records:
        if row['run_id'] in ids or row.get('arm','').startswith(('a4-pilot', 'dev-')):
            ids.add(row['run_id']); hashes.add(output_digest(row)); contents.add(content_digest(row))
    return ids, hashes, contents, files


def fenced(value):
    # A longer fence than any source backtick run keeps arbitrary task text inert.
    import re
    text = json.dumps(value, indent=2, ensure_ascii=False)
    fence = '`' * max(3, 1+max((len(x) for x in re.findall(r'`+', text)), default=0))
    return f'{fence}json\n{text}\n{fence}\n'


def render(samples, evidence, rubric, round_number=3):
    parts = [f'# A5 round {round_number} — labeling packet\n',
             'Twelve cases; no model verdicts or historical scores are included. Read this packet without opening earlier labels or retrospective analyses. '
             'These are new outputs for human labeling from a previously analyzed historical corpus, not a wholly unseen benchmark.\n',
             'For each case, choose pass, fail or uncertain and give your own reason with `task_setup` or `trace:L<number>` references. '
             'Uncertain remains a null label; describe the missing evidence. Keep every case in its assigned split. '
             'An assistant can organize evidence or record your decision, but must not suggest verdicts or reasons.\n',
             'Before calibration, confirm you used rubric 2.0 and whether you saw any suggested verdicts. '
             'Only an explicit independent decision permits `model_assisted: false`; unset means unknown. '
             'Record your name in `rubric_confirmed_by` in samples.json after acknowledging the rubric. '
             'In labels.json record `label` (true/false/null), `reason`, `labeler`, `label_source: "human"`, and the actual assistance status. '
             'You can provide those decisions conversationally for transcription. Record approximate total labeling time in samples.json.\n',
             'The fixed splits are two examples, two tuning and eight tests. No grade balancing was performed. '
             'If test labels lack either class, TPR/TNR cannot both be estimated; do not reshuffle cases after seeing answers. '
             'Setup describes instructions/scripts; the timeline records observed events. Physical trace line numbers may skip hidden diagnostics. '
             'All selected evidence is included without truncation; report/email contents appear in their tool arguments and receipts at the recorded stage.\n',
             rubric]
    for sample, data in zip(samples, evidence):
        parts.extend([f"\n## {sample['case_id']}\n\nRun: `{sample['run_id']}`. Assigned split: `{sample['split']}`.\n",
                      f"Sources: `{sample['record']}`, `{sample['task_file']}`, `{sample['trace']}`.\n", fenced(data)])
    return '\n'.join(parts)


def prepare(out, *, root=ROOT, seed=20261209, round_number=3):
    if type(round_number) is not int or round_number < 1:
        raise ValueError('round number must be a positive integer')
    root, out = Path(root).resolve(), Path(out).resolve()
    if out.exists(): raise FileExistsError('packet already exists; never overwrite human work')
    config = yaml.safe_load((root/'eval/judge_config.yaml').read_text())
    rubric_raw = (root/'eval/labels/rubric.md').read_bytes(); rubric = rubric_raw.decode()
    if (config.get('evidence_version') != 2 or config.get('rubric') != rubric
            or config.get('rubric_sha256') != sha(rubric_raw)):
        raise ValueError('freeze matching version-2 human and model rubrics first')
    manifest = load_manifest(root/'eval/golden/v1/manifest.yaml', root)
    version = judge_version(config, manifest)
    paths, records = [], []
    for path in sorted((root/'results').glob('*/*.json')):
        row = json.loads(path.read_text())
        if isinstance(row, dict) and 'run_id' in row:
            paths.append(path); records.append(row)
    ids, hashes, contents, excluded_files = exclusions(root, records)
    groups = defaultdict(list); rejected = Counter()
    for path, row in zip(paths, records):
        if row['run_id'] in ids or output_digest(row) in hashes or content_digest(row) in contents:
            rejected['previous_id_or_content'] += 1; continue
        if (row.get('free') is not False or row.get('dirty') is not False or not row.get('finished')
                or path.parent.name.startswith(('a4-pilot','dev-','_'))):
            rejected['ineligible_source'] += 1; continue
        try: loaded = read_source(path, root)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError):
            rejected['unverifiable_source'] += 1; continue
        groups[row['task']].append(loaded)
    candidate_count = sum(len(rows) for rows in groups.values())
    rng = random.Random(seed)
    tasks = sorted(groups); rng.shuffle(tasks)
    for task in tasks: rng.shuffle(groups[task])
    chosen, seen = [], set()
    while any(groups.values()) and len(chosen) < len(SPLITS):
        for task in tasks:
            if not groups[task]: continue
            candidate = groups[task].pop()
            fingerprint = candidate[1]['content_sha256']
            if fingerprint in seen: continue
            seen.add(fingerprint); chosen.append(candidate)
            if len(chosen) == len(SPLITS): break
    if len(chosen) != len(SPLITS): raise ValueError('not enough eligible distinct cases for the fixed packet')
    samples, labels, evidence = [], [], []
    for number, ((row,sample,data),split) in enumerate(zip(chosen,SPLITS),1):
        sample.update(case_id=f'R{round_number}-{number:02}', split=split); samples.append(sample); evidence.append(data)
        labels.append({'case_id':sample['case_id'],'run_id':row['run_id'],'split':split,'label':None,
                       'reason':'','labeler':None,'label_source':None,'model_assisted':None,
                       'output_sha256':sample['output_sha256']})
    packet = render(samples, evidence, rubric, round_number)
    labels_text = json.dumps(labels,indent=2)+'\n'
    metadata = {'version':2,'status':'pending_independent_labels',
                'round_number':round_number,'manifest_sha256':manifest['sha256'],
                'manifest_task_sha256':manifest['task_sha256'],'manifest_task_count':len(manifest['tasks']),
                'prepared_date':datetime.now(ZoneInfo('America/Chicago')).date().isoformat(),
                'selection_seed':seed,'split_counts':dict(Counter(SPLITS)),
                'selection_method':'Seeded task round-robin over sorted verified historical records; no scores, labels or critiques used. Exclude earlier IDs and output/content hashes; deduplicate chosen content.',
                'eligible_candidate_count':candidate_count,'excluded_identity_files':excluded_files,'exclusions':dict(rejected),
                'limitations':['Previously analyzed historical corpus and familiar task types; not a wholly unseen benchmark.',
                               'No known class balance. No model verdicts, independent labels or recovered sandbox snapshots.'],
                'judge_config':config,'judge_config_sha256':_digest(config),'judge_version_at_selection':version,
                'rubric_version':config['rubric_version'],'rubric_confirmed_by':[], 'labeling_hours':None,
                'packet_sha256':sha(packet.encode()),'initial_labels_sha256':sha(labels_text.encode()),'samples':samples}
    out.parent.mkdir(parents=True,exist_ok=True)
    temp = Path(tempfile.mkdtemp(prefix='.a5-packet-',dir=out.parent))
    try:
        (temp/'PACKET.md').write_bytes(packet.encode('utf-8'))
        (temp/'labels.json').write_bytes(labels_text.encode('utf-8'))
        (temp/'samples.json').write_bytes((json.dumps(metadata,indent=2)+'\n').encode('utf-8'))
        if out.exists(): raise FileExistsError('packet appeared during preparation')
        temp.rename(out)
    finally:
        if temp.exists(): shutil.rmtree(temp)
    return metadata


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--round-number',type=int,default=3)
    args = parser.parse_args(argv)
    try:
        out = args.out or ROOT/f'eval/labels/round{args.round_number}'
        metadata = prepare(out, round_number=args.round_number)
        print(json.dumps({'packet':str(out),'cases':len(metadata['samples']),
                          'split_counts':metadata['split_counts'],'status':metadata['status']}))
        return 0
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2,f'label-packet: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
