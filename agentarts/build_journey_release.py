"""Build the offline workflow overlay and two isolated AgentArts Code-node probes."""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
VERSION = 'v0.2.6-ab'
RELEASE = ROOT / 'agentarts' / 'releases' / VERSION
SOURCE = ROOT / 'agentarts' / 'journey_workflow.py'
MAIN_BACKUP = ROOT / 'agentarts' / 'exports' / 'TravelGuard_Main.jsonl'
WORKFLOW_BACKUP = ROOT / 'agentarts' / 'exports' / 'TravelGuard_workflows.jsonl'
NAMES = {'plan': 'WF_PlanPipeline', 'replan': 'WF_Replan'}
PROBES = {'plan': 'WF_JourneyPlan_v026ab_Probe', 'replan': 'WF_JourneyReplan_v026ab_Probe'}


def read_records(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()]


def fingerprint(path):
    return sha256(path.read_text(encoding='utf-8').encode('utf-8')).hexdigest()


def code_node(template, intent):
    node = deepcopy(template)
    node['name'] = '检查行程契约'
    node['configs']['code'] = SOURCE.read_text(encoding='utf-8')
    node['inputs'][0]['description'] = '原始请求 JSON 字符串'
    node['inputs'].append({
        'name': 'expected_intent', 'type': 'string', 'description': '工作流固定意图', 'required': True,
        'source': 'user', 'reflection': False, 'value': {'type': 'literal', 'content': intent, 'hint': ''},
    })
    route = deepcopy(node['outputs'][0])
    route.update(name='route', description='single、journey 或 invalid')
    node['outputs'].insert(0, route)
    node['outputs'][1]['description'] = '多城契约结果 JSON 字符串'
    return node


def isolated_probe(seed, original_gate, intent):
    probe = deepcopy(seed)
    name = PROBES[intent]
    resource_id = str(uuid5(NAMESPACE_URL, f'https://travelguard.example/offline/{VERSION}/{name}'))
    description = f'{VERSION} 多城 {intent} 契约离线探针，使用隔离工作流回放'
    probe.update(resource_id=resource_id, resource_name=name, level2_resources=[])
    probe['metadata'].update(id=resource_id, name=name, code=name, description=description, avatar='',
                             status='draft', visibility='private', dsl_path='', ir_path='', last_version_id='',
                             published_at=0, deploy_wf_version=0, test_status=0, trace_id='')
    dsl = probe['dsl']
    dsl.update(id=resource_id, name=name, description=description)
    dsl['configs'].update(default_model={}, default_model_switch=False)
    dsl['nodes'] = [code_node(original_gate, intent) if node['type'] == 'Code' else node for node in dsl['nodes']]
    return probe


def workflow_overlay(row, intent):
    dsl = row['dsl']
    end = next(node for node in dsl['nodes'] if node['type'] == 'End')
    reference = next(parameter['value']['content'] for parameter in end['inputs'] if parameter['name'] == 'result')
    legacy_entry = next(edge['target'] for edge in dsl['edges'] if edge['source'] == 'node_start')
    legacy_version = row['release_version']
    return {
        'workflow': NAMES[intent], 'version_candidate': VERSION,
        'legacy_version': legacy_version['version_name'], 'legacy_version_id': legacy_version['version_id'],
        'entry': {'node_id': 'node_start', 'parameter': 'query'},
        'gate': {'node': '检查行程契约', 'code': SOURCE.relative_to(ROOT).as_posix(),
                 'query_input': 'query', 'expected_intent': intent, 'outputs': {'route': 'string', 'result_json': 'string'}},
        'condition': {'input': '检查行程契约.route', 'operator': 'equals', 'value': 'single',
                      'then_node_id': legacy_entry, 'else_node': '汇聚行程结果'},
        'merge': {'node': '汇聚行程结果', 'strategy': 'first_non_empty', 'output': 'Group1', 'type': 'string',
                  'variables_in_priority_order': [
                      {'node_id': reference['ref_node_id'], 'parameter': reference['ref_var_name']},
                      {'node': '检查行程契约', 'parameter': 'result_json'},
                  ]},
        'end': {'node_id': end['id'], 'input': 'result', 'reference': '汇聚行程结果.Group1',
                'response_template': end['configs']['response_template'], 'output': 'response_content'},
    }


def artifacts():
    main = {row['resource_name']: row for row in read_records(MAIN_BACKUP)}
    seed = next(row for row in read_records(WORKFLOW_BACKUP)
                if row['resource_name'] == 'WF_Verify' and 'release_version' not in row)
    gate = next(node for node in seed['dsl']['nodes'] if node['type'] == 'Code')
    probes = ''.join(json.dumps(isolated_probe(seed, gate, intent), ensure_ascii=False, separators=(',', ':')) + '\n'
                     for intent in NAMES)
    manifest = {
        'version_candidate': VERSION, 'state': 'offline', 'source_commit': '11c7197a8acbf32fd847fa364cccd4a6d41f0600',
        'rollback_snapshot': {'controller_version': 'v0.2.5-ab', 'controller_version_id': '1796739489829',
                              'digest_format': 'sha256 of UTF-8 text with LF line endings',
                              'native_files': {path.relative_to(ROOT).as_posix(): fingerprint(path)
                                               for path in (MAIN_BACKUP, WORKFLOW_BACKUP)}},
        'controller': {'name': 'TravelGuard_Main', 'version_candidate': VERSION, 'routes': NAMES,
                       'action': 'Terminal', 'prompt_append': (
                           '顶层 intent 决定唯一的子工作流。将当前完整 JSON 原样传入 query，保留 scope、schema_version、'
                           'grounded_stops、版本和有效异常字段。子工作流自行区分单城与多城。'
                           '直接终止并返回该子工作流 End 给出的原始 JSON，保留全部字段、顺序和数据模式。'
                       )},
        'workflows': [workflow_overlay(main[name], intent) for intent, name in NAMES.items()],
        'probe_export': 'TravelGuard_Journey_Probes.jsonl', 'gate_source_sha256': fingerprint(SOURCE),
        'simulation_inputs': {intent: f'inputs/journey-{intent}.json' for intent in NAMES},
    }
    return {'manifest.json': json.dumps(manifest, ensure_ascii=False, indent=2) + '\n',
            'TravelGuard_Journey_Probes.jsonl': probes}


def write_archive(destination):
    members = [MAIN_BACKUP, WORKFLOW_BACKUP, MAIN_BACKUP.parent / 'README.md', SOURCE, Path(__file__),
               RELEASE / 'README.md', RELEASE / 'manifest.json', RELEASE / 'TravelGuard_Journey_Probes.jsonl',
               *(RELEASE / 'inputs' / f'journey-{intent}.json' for intent in NAMES),
               ROOT / 'docs' / 'api_contract.md', ROOT / 'docs' / 'agentarts_cloud_restore_runbook.md',
               ROOT / 'docs' / 'agentarts_restore_checklist.md']
    with ZipFile(destination, 'x') as archive:
        for path in sorted(members):
            member = ZipInfo(path.resolve().relative_to(ROOT).as_posix())
            archive.writestr(member, path.read_text(encoding='utf-8').encode(), ZIP_DEFLATED)
    with ZipFile(destination) as archive:
        corrupt = archive.testzip()
        if corrupt is not None:
            raise SystemExit(f'Damaged backup entry: {corrupt}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check the committed files against their sources')
    parser.add_argument('--archive', type=Path, help='Write a new offline backup ZIP')
    options = parser.parse_args()
    for name, contents in artifacts().items():
        path = RELEASE / name
        if options.check:
            if not path.is_file() or path.read_text(encoding='utf-8') != contents:
                raise SystemExit(f'{name} does not match the workflow sources')
        else:
            path.write_text(contents, encoding='utf-8', newline='\n')
    if options.archive:
        write_archive(options.archive)


if __name__ == '__main__':
    main()
