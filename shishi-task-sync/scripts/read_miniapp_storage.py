import argparse
from bridge import resolve, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binding-code')
    parser.add_argument('--client')
    args = parser.parse_args()
    folder, state = resolve(args)
    return dict(available=state['paired'], updatedAt=state['updatedAt'],
                pending=len(list(folder.glob('msg-*.json'))), tasks=state['tasks'])


if __name__ == '__main__':
    run(main)
