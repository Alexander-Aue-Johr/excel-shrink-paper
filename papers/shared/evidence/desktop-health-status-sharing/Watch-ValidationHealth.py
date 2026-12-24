"""Bounded desktop-health monitoring; asks owned workers to stop at a safe boundary."""

import collections

import json

from pathlib import Path

import psutil

from validation_controller_identity import matches_controller_instance
from health_state_publication import publish_health_json
from validation_controller_roster import ControllerRoster
from health_controller_snapshots import ControllerSnapshots

import shutil

import time



BASE = Path('J:/deltasieve-work/post-icde2027/paper-aligned')

OUT = Path('I:/deltasieve-work/dwm-trace-analysis/validation-health-20261205')

OUT.mkdir(exist_ok=True)

NAMES = [

    'production-v112-worker1-opening-retry-2957-20261205',

    'production-v112-worker1-batch0007-resume-20261205',

    'production-v112-worker1-batch0008-resume-20261206',

    'production-v112-worker1-batch0009-resume-20261206',

    'production-v112-worker1-batch0010-resume-20261206',

    'production-v112-worker1-batch0011-resume-20261206',

    'production-v113-worker1-batch0001-resume-20261206',
    'production-v114-worker1-batch0001-resume-20261206',
    'production-v114-worker1-batch0002-throughput-20261206',
    'production-v114-worker2-batch0001-throughput-20261206',
    'production-v114-worker2-batch0002-resume-20261206',

    'production-v112-worker2-batch0002-resume-20261205',

    'production-v112-worker2-batch0003-resume-20261206',

]

ROSTER_PATH = BASE / 'validation-controller-roster.json'
controller_roster = ControllerRoster(NAMES)
controller_states = ControllerSnapshots()
watcher_process = psutil.Process()
watcher_pid = watcher_process.pid
watcher_birth = watcher_process.create_time()


def request_boundary_stop(active, reason):
    for item in active:
        root = Path('I:/deltasieve-work/post-icde2027') / item['name']
        if not root.is_dir():
            continue
        try:
            (root / 'stop-after-current').write_text(reason + '\n')
        except OSError as error:
            print(f'Could not request boundary stop for {item["name"]}: {error}', flush=True)


recent = collections.deque(maxlen=720)

previous_dwm = {}

previous_time = time.monotonic()

pressure_since = None

last_history_write = 0

psutil.cpu_percent()

while True:

    now = time.monotonic()
    previous_roster_error = controller_roster.error
    previous_roster_sha256 = controller_roster.sha256
    controller_roster.refresh(ROSTER_PATH, now)
    if controller_roster.error != previous_roster_error:
        print(f'Controller roster read status: {controller_roster.error}', flush=True)
    if controller_roster.sha256 != previous_roster_sha256:
        print(f'Accepted controller roster {controller_roster.sha256}', flush=True)

    dwm = {}

    wsl = []

    for process in psutil.process_iter(['name']):

        try:

            name = (process.info['name'] or '').lower()

            if name == 'dwm.exe':

                dwm[process.pid] = sum(process.cpu_times()[:2])

            elif name == 'vmmemwsl':

                wsl.append(process.pid)

        except psutil.Error:

            continue

    dwm_cpu = sum(max(0, value - previous_dwm.get(pid, value)) for pid, value in dwm.items()) / max(now - previous_time, .1) * 100

    previous_dwm, previous_time = dwm, now

    cpu = psutil.cpu_percent()

    ram = psutil.virtual_memory().available / 2**30

    free = {drive: round(shutil.disk_usage(drive + ':/').free / 2**30, 2) for drive in ['C', 'D', 'E', 'F', 'G', 'I', 'J', 'V']}

    active = []

    for name in controller_roster.names:

        state_path = BASE / (name + '-state.json')

        state = controller_states.read(state_path, now)
        if state is None:
            continue

        try:

            process = psutil.Process(state['controller_pid'])

            if matches_controller_instance(state, process_id=process.pid,

                    process_birth=process.create_time(), command=process.cmdline(),

                    launcher=BASE / ('run-' + name + '.py')):

                active.append({'name': name, 'pid': process.pid, 'queue_index': state.get('queue_index'), 'phase': state.get('phase')})

        except (psutil.Error, ValueError, KeyError):

            continue

    pressure = dwm_cpu > 80 or cpu > 85 or ram < 10 or bool(wsl)

    pressure_since = (pressure_since or now) if pressure else None

    action = None

    roster_unavailable_seconds = controller_roster.unavailable_for(now)
    state_unavailable_seconds = controller_states.unavailable_for(now)
    if roster_unavailable_seconds >= 30 or state_unavailable_seconds >= 30 or (pressure_since is not None and now - pressure_since >= 30):
        action = 'requested_stop_at_workbook_boundary'
        if roster_unavailable_seconds >= 30:
            reason = 'Controller registry unavailable for 30 seconds; inspect before resuming.'
        elif state_unavailable_seconds >= 30:
            reason = 'Controller state unavailable for 30 seconds; inspect before resuming.'
        else:
            reason = 'Desktop health watchdog: sustained resource pressure. Inspect before resuming.'
        request_boundary_stop(active, reason)

    record = dict(
        timestamp=time.time(),
        dwm_one_core_percent=round(dwm_cpu, 1),
        system_cpu_percent=cpu,
        available_ram_gib=round(ram, 2),
        disk_free_gib=free,
        wsl_pids=wsl,
        active=active,
        sustained_pressure_seconds=round(now-pressure_since, 1) if pressure_since else 0,
        action=action,
        controller_roster_sha256=controller_roster.sha256,
        controller_roster_error=controller_roster.error,
        controller_state_errors=dict(controller_states.errors),
        controller_state_unavailable_seconds=round(state_unavailable_seconds, 1),
        controller_roster_unavailable_seconds=round(roster_unavailable_seconds, 1),
        registered_controller_count=len(controller_roster.names),
        watcher_pid=watcher_pid,
        watcher_birth=watcher_birth,
    )

    recent.append(record)

    if not publish_health_json(OUT / 'current.json', record):
        print('Health snapshot remains locked; requesting boundary stop and continuing monitoring.', flush=True)
        request_boundary_stop(active, 'Health snapshot publication is blocked. Inspect watcher before resuming.')


    if now - last_history_write >= 60:

        last_history_write = now

        owned = []

        for item in active:

            try:

                controller = psutil.Process(item['pid'])

                memory = controller.memory_info()

                descendants = controller.children(recursive=True)

                child_totals = dict(sampled_processes=0, resident_bytes=0, committed_bytes=0, handles=0)

                for child in descendants:

                    try:

                        child_memory = child.memory_info()

                        child_totals['resident_bytes'] += child_memory.rss

                        child_totals['committed_bytes'] += child_memory.vms

                        child_totals['handles'] += child.num_handles()

                        child_totals['sampled_processes'] += 1

                    except psutil.Error:

                        continue

                owned.append(dict(pid=controller.pid, birth=controller.create_time(), handles=controller.num_handles(), resident_bytes=memory.rss, committed_bytes=memory.vms, descendants=len(descendants), descendant_resources=child_totals))

            except psutil.Error:

                continue

        pool = Path('G:/deltasieve-work/post-icde2027/production-v43-20261201/profiles')

        history = dict(record, controller_resources=owned, shared_profile_slots=len(list(pool.glob('slot-*'))))

        history_path = OUT / time.strftime('minute-observations-%Y%m%d.jsonl', time.gmtime(record['timestamp']))

        with history_path.open('a', encoding='utf-8') as stream:

            stream.write(json.dumps(history) + '\n')

        if not publish_health_json(OUT / 'recent.json', list(recent)):
            print('Recent-health history remains locked; current monitoring continues.', flush=True)

    time.sleep(5)



