"""Only accept new structured records. Never execute model output."""
from editor import DB, SECTIONS, allowed, official, validtext, today
from pathlib import Path
import json, sys

def validate(row):
    assert set(row)-{'topic'}=={'date','section','title','summary','sources'}
    assert today.fromisoformat(row['date'])<=today
    assert row['section'] in SECTIONS
    assert all(validtext(row[k]) for k in ('title','summary'))
    sources=row['sources']
    if 'topic' in row:
        assert len(sources)==1 and ('<tr><td>'+row['topic']+'</td>') in Path('index.html').read_text()
    assert 1<=len(sources)<=10
    assert all(set(s)=={'source','url'} and allowed(s) for s in sources)
    assert len({s['source'] for s in sources})>=2 or (
        sources[0]['source'] in official and 'news.google.com' not in sources[0]['url'])

if __name__=='__main__':
    old=json.loads(DB.read_text()) if DB.exists() else []
    data=json.loads(Path(sys.argv[1]).read_text())
    count=len(data)-len(old)
    assert 0<=count<=4 and data[count:]==old
    for row in data[:count]:
        validate(row)
    DB.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    if count:
        readme=Path('README.md')
        marker='<!-- daily-editor -->'
        text=readme.read_text().split(marker)[0].rstrip()
        readme.write_text(text+'\n\n'+marker+'\nLatest automated editorial update on '+str(today)+
                          '. See the [sourced timeline](https://hence4thtranscends.github.io/GTA6/#news).\n')
