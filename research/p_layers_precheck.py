"""Planner pre-check for the layers build (LAYERS_PLAN.md): per-team event counts per layer, location coverage,
and whether pass receivers can be placed from tracking at the pass endFrame. Two tracked games per team."""
import json, glob, gzip, collections, pandas as pd
R='data/raw/source/data'
al=pd.read_csv(f'{R}/player_id_aliases.csv'); canon=dict(zip(al.player_id,al.canonical_player_id)); C=lambda i: canon.get(i,i)
teams={1328:'Dreamland',1322:'Breogan',1331:'Zaragoza'}
games={}
for f in glob.glob(f'{R}/matches/*/*_game_data.json'):
    g=json.load(open(f)); games[g['gameId']]=g
for tid,name in teams.items():
    gids=[g for g,v in games.items() if tid in (v['homeTeam']['teamId'],v['awayTeam']['teamId'])]
    cnt=collections.Counter(); loc=collections.Counter(); per=collections.defaultdict(collections.Counter)
    for gid in gids:
        d=json.load(open(glob.glob(f'{R}/matches/{gid}/*_dynamic_events.json')[0]))
        for tab,who,locf in [('shots','shooterId','location'),('drives','ballhandlerId','location'),('passes','passerId','passerLoc'),
                             ('picks','ballhandlerId','location'),('touches','playerId','location'),('turnovers','turnedOverId','location'),
                             ('handoffs','setterId','location'),('isolations','ballhandlerId','location'),('posts','ballhandlerId','location'),
                             ('off_ball_screens','cutterId','location')]:
            for k in d[tab]:
                if k.get('offTeamId')!=tid: continue
                cnt[tab]+=1; loc[tab]+=bool(k.get(locf)); per[tab][C(k[who])]+=1
                if tab=='drives': loc['drives_endLoc']+=bool(k.get('endLoc'))
                if tab=='passes': loc['passes_endFrame']+=k.get('endFrame') is not None; cnt['assists']+=bool(k.get('assistOpp'))
        cnt['chances']+=sum(1 for c in d['chances'] if c['offTeamId']==tid)
        cnt['closeouts_def']+=sum(1 for c in d['closeouts'] if c.get('defTeamId')==tid)
    print(f'== {name} ({tid}) games {gids}')
    print('  events:',dict(cnt)); print('  with location:',dict(loc))
    for tab in ('shots','drives','passes','picks'):
        top=per[tab].most_common(3); print(f'  top {tab}:',top)
