import argparse
from bridge import locate, run


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--binding-code', required=True)
    args = parser.parse_args()
    folder, state = locate(args.binding_code)
    return dict(available=state['paired'], updatedAt=state['updatedAt'],
                pending=len(list(folder.glob('msg-*.json'))), tasks=state['tasks'])


if __name__ == '__main__':
    run(main)
