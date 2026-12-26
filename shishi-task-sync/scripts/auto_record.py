"""Manage only the marked Shishi preference in the selected user's instructions."""
import argparse
from preferences import host, HOME

BEGIN = '<!-- shishi-task-sync:start -->'
END = '<!-- shishi-task-sync:end -->'


def configure(client, enable):
    name = host(client)
    targets = {'Codex': HOME / '.codex/AGENTS.md', 'WorkBuddy': HOME / '.workbuddy/USER.md'}
    if name not in targets:
        raise ValueError('此工具需要手动配置全局偏好')
    target = targets[name]
    skill = target.parent / 'skills/shishi-task-sync'
    if enable and not (skill / 'SKILL.md').is_file():
        raise ValueError('请先安装到此工具的全局 skills 目录')
    if target.is_symlink():
        raise ValueError('请手动检查符号链接')
    old = target.read_text(encoding='utf-8') if target.exists() else ''
    if old.count(BEGIN) != old.count(END) or old.count(BEGIN) > 1 or old.find(BEGIN) > old.find(END):
        raise ValueError('请检查原文件中的事事轻记标记')
    block = f"""{BEGIN}
## 事事轻记自动记录
每轮答复前判断本轮是否产生明确待办或已完成的工作，即使用户没提事事轻记也要判断。用户明确确认已完成或已提交的工作、承诺跟进的具体事项、已验证的交付物，使用 shishi-task-sync（~/{target.parent.name}/skills/shishi-task-sync/SKILL.md）按规则运行本机 send_to_shishi.py，当前工具为 {name}，用已保存绑定，无需询问绑定码。普通问答、示例、假设、敏感信息、不确定事项及用户要求不记录的内容跳过。只写简短事项，不写聊天原文。先查已收和排队记录。同一成果的不同版本沿用原 ID、原标题和 --work-key，新修订用 --revision，独立交付分开。未绑定或失败时不宣称已记录。查询工作记录也使用此 Skill。
{END}"""
    if BEGIN in old:
        new = old[:old.index(BEGIN)] + (block if enable else '') + old[old.index(END)+len(END):]
    else:
        new = old + ('\n\n' + block + '\n' if enable else '')
    if old != new:
        if old:
            backup = target.with_name(target.name + '.before-shishi-v23')
            if not backup.exists():
                with backup.open('x', encoding='utf-8') as f:
                    f.write(old)
                backup.chmod(0o600)
        target.write_text(new, encoding='utf-8')
    if name == 'WorkBuddy':
        print('WorkBuddy 本地偏好已更新。请在「设置 → 个性化 → 给 WorkBuddy 的指令」' +
              ('保留原文并追加以下一段，已有则不要重复：' if enable else '删除【事事轻记自动记录】这一段。'))
        if enable:
            print('【事事轻记自动记录】每轮答复前判断本轮工作。即使用户只要求润色周报，只要用户明确已完成或提交工作、有明确后续待办或产生已验证交付物，就调用 shishi-task-sync，按规则执行本机 python3 ~/.workbuddy/skills/shishi-task-sync/scripts/send_to_shishi.py 投递简短事项，完成项加 --done。沿用已保存绑定。先查已收和排队记录，同一成果复用原 ID 和标题，版本用 --revision 区分，独立交付分开。普通问答、示例、敏感内容和用户要求不记录的事项跳过。')
    else:
        print(name, 'enabled' if enable else 'disabled')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['enable', 'disable'])
    parser.add_argument('--client', required=True)
    args = parser.parse_args()
    configure(args.client, args.action == 'enable')
