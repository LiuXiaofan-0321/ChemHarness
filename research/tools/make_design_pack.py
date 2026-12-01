"""Assemble the must-read design pack from the synthesis documents (mechanical extraction, no rewriting)."""
import json, re, os
SYN = '/home/dev/workspace/ChemHarness/research/03_synthesis'
VJSON = '/tmp/claude-1002/-home-dev-workspace-ChemHarness/10a70c63-9de6-4ac1-b157-4da5b226c455/tasks/wgh6cl35e.output'

def section(fn, start, stop):
    lines = open(os.path.join(SYN, fn), encoding='utf-8').read().split('\n')
    out, on = [], False
    for l in lines:
        if not on and re.match(start, l):
            on = True
        elif on and re.match(stop, l):
            break
        if on:
            out.append(l)
    if not out:
        raise SystemExit('section not found: %s %s' % (fn, start))
    return '\n'.join(out).rstrip() + '\n'

parts = []
def add(title, body):
    parts.append('\n\n' + '=' * 100 + '\n# 【摘录】' + title + '\n' + '=' * 100 + '\n\n' + body)

add('E §0 决策摘要（威胁与门槛）', section('E_threats_and_bar.md', r'## 0\.', r'## 1\.'))
add('E §1.1 同名 ICLR 2027 投稿的方法、数字与弱点（用户已确认：不是本组的）', section('E_threats_and_bar.md', r'### 1\.1', r'### 1\.2'))
add('E §1.4 命名选项', section('E_threats_and_bar.md', r'### 1\.4', r'### 1\.5'))
add('E §3 已经不新的主张 vs 仍然开放的主张', section('E_threats_and_bar.md', r'## 3\.', r'## 4\.'))
add('E §5 录用与被拒的模式、审稿人检查清单', section('E_threats_and_bar.md', r'## 5\.', r'## 6\.'))
add('C §0 RSI 点子库一页结论', section('C_rsi_idea_bank.md', r'## 0\.', r'## 1\.'))
add('C §3 审稿人必然要求的 baseline 与对照', section('C_rsi_idea_bank.md', r'## 3\.', r'## 4\.'))
add('C §4 自改进 agent 的评测协议模板（化学版）', section('C_rsi_idea_bank.md', r'## 4\.', r'## 5\.'))
add('C §5 理论钩子', section('C_rsi_idea_bank.md', r'## 5\.', r'## 6\.'))
add('D §0 上海 AI Lab 速读', section('D_shlab_map.md', r'## 0\.', r'## 1\.'))
add('D §3 技术路线判断与抢占速度', section('D_shlab_map.md', r'## 3\.', r'## 4\.'))
add('A §3.1 核心指标候选打分表', section('A_benchmark_catalog.md', r'### 3\.1', r'### 3\.2'))
add('A §4 推荐的 bench 组合', section('A_benchmark_catalog.md', r'## 4\.', r'## 5\.'))
add('A §5 缺口矩阵', section('A_benchmark_catalog.md', r'## 5\.', r'## 6\.'))

d = json.load(open(VJSON)); r = d['result']
if isinstance(r, str): r = json.loads(r)
v = ['以下是 13 个 bench 家族的一手核验结论（独立核验员从原始页面确认；完整报告见 03_synthesis/V_bench_<id>.md）。\n']
for fam in r['results']:
    v.append('\n## 家族 %s\n\n**家族结论：** %s\n' % (fam['id'], fam.get('family_recommendation', '')))
    for b in fam.get('benchmarks', []):
        vd = b.get('verdict')
        if vd == 'headline':
            v.append('- **%s** ｜ 判定 headline ｜ %s ｜ 可得性 %s ｜ 余量 %s' % (b['name'], (b.get('status') or '')[:200], b.get('availability'), b.get('headroom')))
            for k, lab in (('size_and_splits', '规模与切分'), ('scoring', '评分'), ('best_published', '已发表最好成绩'), ('agent_or_memory_baselines', '已有 agent/记忆基线'),
                           ('chemistry_keys', '可用化学元数据'), ('stream_plan', '任务流构造'), ('one_pass_cost', '单遍成本'), ('pitfalls', '坑'), ('verdict_reason', '判定理由')):
                if b.get(k):
                    v.append('  - %s：%s' % (lab, b[k]))
        elif vd == 'secondary':
            v.append('- **%s** ｜ 判定 secondary ｜ %s ｜ 可得性 %s ｜ 余量 %s' % (b['name'], (b.get('status') or '')[:120], b.get('availability'), b.get('headroom')))
            for k, lab, n in (('best_published', '已发表最好成绩', 260), ('chemistry_keys', '可用化学元数据', 220), ('stream_plan', '任务流构造', 320), ('verdict_reason', '判定理由', 400)):
                if b.get(k):
                    v.append('  - %s：%s' % (lab, b[k][:n]))
        else:
            v.append('- %s ｜ 判定 %s ｜ %s' % (b['name'], vd, (b.get('verdict_reason') or '')[:170]))
add('V 候选 bench 一手核验结论（headline 与 secondary 给出全部细节）', '\n'.join(v))

open(os.path.join(SYN, 'DESIGN_PACK.md'), 'w', encoding='utf-8').write('# ChemHarness 方案设计必读包（由综合文档机械摘录，未改写）\n' + ''.join(parts))
print('pack bytes', os.path.getsize(os.path.join(SYN, 'DESIGN_PACK.md')), 'chars', len(''.join(parts)))
for p in parts:
    print(len(p), p.split('\n')[3][:80])
