"""Bounded recovery of the GTA VI workflows. Only trusted main runs are eligible."""
from datetime import datetime, timezone, timedelta
import json
import os
import subprocess
import sys

TARGETS = {'news.yml': 30, 'editor.yml': 30, 'health.yml': 192}
PAGES = 'dynamic/pages/pages-build-deployment'
BAD = {'failure','timed_out','startup_failure','action_required','stale','cancelled','skipped'}


def decide(state, run, hours, now):
    if state == 'disabled_inactivity' and hours:
        return 'enable'
    if state == 'disabled_manually':
        return 'paused'
    if state != 'active':
        return 'alert'
    if not run:
        return 'dispatch' if hours else 'ok'
    age = now - datetime.fromisoformat(run['updated_at'])
    if run['status'] != 'completed':
        return 'alert' if age > timedelta(hours=2) else 'busy'
    if run['conclusion'] == 'success':
        return 'dispatch' if hours and age > timedelta(hours=hours) else 'ok'
    if run['conclusion'] not in BAD:
        return 'alert'
    if not hours:
        return 'rerun' if run['run_attempt'] == 1 else 'alert'
    if run['event'] == 'workflow_dispatch' and run['actor']['login'] == 'github-actions[bot]':
        return 'alert'
    return 'dispatch'


def api(path, method='GET', body=None):
    cmd = ['gh','api','--method',method,'repos/'+os.environ['GITHUB_REPOSITORY']+'/actions/'+path]
    if body:
        cmd.extend(['--input','-'])
    raw=subprocess.check_output(cmd,input=json.dumps(body).encode() if body else None,timeout=40)
    return json.loads(raw) if raw.strip() else {}


def check():
    now=datetime.now(timezone.utc)
    jobs={j['path']:j for j in api('workflows?per_page=100')['workflows']}
    issues=[]
    for filename,hours in [*TARGETS.items(),(PAGES,None)]:
        path='.github/workflows/'+filename if hours else PAGES
        job=jobs.get(path)
        if not job:
            issues.append(filename+' missing')
            continue
        base='workflows/'+str(job['id'])
        try:
            runs=api(base+'/runs?branch=main&per_page=20')['workflow_runs']
            run=next((r for r in runs if r['event'] in ('push','schedule','workflow_dispatch','dynamic')
                      and (r.get('head_repository') or {}).get('full_name')==os.environ['GITHUB_REPOSITORY']),None)
            if runs and not run:
                issues.append(filename+' has no verifiable main run')
                continue
            action=decide(job['state'],run,hours,now)
            link=run['html_url'] if run else job['html_url']
            print(filename,action,link,flush=True)
            if action=='enable':
                api(base+'/enable','PUT')
                action='dispatch'
            if action=='dispatch':
                api(base+'/dispatches','POST',{'ref':'main'})
            elif action=='rerun':
                api('runs/'+str(run['id'])+'/rerun','POST')
            elif action=='alert':
                issues.append(filename+' needs attention. '+link)
        except Exception as exc:
            issues.append(filename+' recovery API error '+type(exc).__name__)
    for issue in issues:
        print('::error::'+issue)
    if issues:
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as stream:
            stream.write('### Recovery needs attention\n'+'\n'.join('- '+i for i in issues))
        sys.exit(1)


def test():
    now=datetime.now(timezone.utc)
    r=dict(status='completed',updated_at=now.isoformat(),event='schedule',conclusion='failure',run_attempt=1)
    def result(hours=30, **changes):
        return decide('active',r|changes,hours,now)
    assert result()=='dispatch'
    assert result(conclusion='success')=='ok'
    assert result(conclusion='success',updated_at=(now-timedelta(hours=31)).isoformat())=='dispatch'
    assert result(192,conclusion='success',updated_at=(now-timedelta(days=7)).isoformat())=='ok'
    assert result(status='queued')=='busy'
    assert result(None)=='rerun'
    assert result(None,run_attempt=2)=='alert'
    assert result(event='workflow_dispatch',actor={'login':'github-actions[bot]'})=='alert'
    assert decide('disabled_manually',r,30,now)=='paused'
    assert decide('disabled_inactivity',r,30,now)=='enable'
    print('Recovery policy tests passed')


if __name__=='__main__':
    test()
    if '--test' not in sys.argv:
        check()
