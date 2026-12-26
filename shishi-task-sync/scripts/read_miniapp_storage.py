import argparse
from bridge import resolve, run
from work_items import context, snapshot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binding-code')
    parser.add_argument('--client')
    parser.add_argument('--conversation')
    args = parser.parse_args()
    folder, state = resolve(args)
    state, live, queued, _ = snapshot(folder, state['code'])
    _, chat = context(args)
    for task in list(live.values()) + list(queued.values()):
        meta = task.pop('workMeta', {})
        task['sameConversation'] = bool(chat and chat in meta.get('conversations', []))
        for key in ('updatedAt', 'iterationCount', 'lastClient'):
            if key in meta:
                task[key] = meta[key]
    return dict(available=state['paired'], updatedAt=state['updatedAt'],
                pending=len(list(folder.glob('msg-*.json'))), tasks=list(live.values()), pendingTasks=list(queued.values()))


if __name__ == '__main__':
    run(main)
