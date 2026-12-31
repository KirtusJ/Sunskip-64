"""Audit a closed link.py JSON Lines recording, plain or gzip, and summarize latency.

No game code is imported. The verifier regenerates the per-attempt draws,
joins the data/ACK events and checks ordered delivery and delivery counters.
It does not prove the content of a packet. See exercise.py for payload tests.
"""
import argparse
from collections import Counter,defaultdict
import gzip
import json
import math
from pathlib import Path
from random import Random


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def quantiles(values):
    if not values:
        return None
    values=sorted(values)
    return {k:round(values[math.ceil(len(values)*p/100)-1],3)
            for k,p in [('min',1e-10),('p50',50),('p95',95),('p99',99),('max',100)]}


def verify_draw(plan, event):
    rng=Random('-'.join(map(str,[plan['seed'],event['flow'],event['direction'],
        event['seq'],event['attempt'],int(event['ack'])])))
    delay=plan['rtt']/2 + rng.uniform(-plan['jitter'],plan['jitter'])
    check(event['delay_ms']==round(delay,3),'Seeded delay mismatch')
    check(event['selected']==(rng.random()<plan['loss']/100),'Seeded loss mismatch')


def verify_cause(plan,event,send):
    cause=event.get('cause','independent')
    if cause=='independent':
        check(send['selected'],'Missing random-loss decision')
        return cause
    f=plan['faults']
    direction=event['direction']
    if cause=='burst':
        check(event['attempt']==1 and not event['ack'],'Only first data attempts may be in bursts')
        check(f['burst_direction'] in ('both',direction),'Wrong burst direction')
        check(f['burst_at']<=event['seq']<f['burst_at']+f['burst_count'],'Bad burst range')
    elif cause=='blackout':
        if event['ack']:
            direction='down' if direction=='up' else 'up'
        check(f['blackout_direction'] in (direction,'both'),'Wrong blackout direction')
        check(-.001<=event['elapsed_ms']-f['blackout_at']<=f['blackout_ms']+.001,'Bad blackout time')
    else:
        raise ValueError('Unknown fault kind')
    return cause


def audit_direction(plan,events):
    attempts={}
    seen={}
    drops=set()
    losses=Counter()
    delivered=[]
    acked={}
    retries=Counter()
    original_lost=set()
    original_issued=set()
    received={}
    duplicates=0
    summary=None
    for row in events:
        op=row['event']
        if op=='summary':
            check(summary is None,'Repeated summary')
            summary=row
            continue
        check(summary is None,'Traffic after summary')
        seq,num=row['seq'],row['attempt']
        if op=='retry':
            check((seq,num-1,False) in attempts and num>1,'Retry without previous attempt')
            retries[row['reason']]+=1
            continue
        ack=row.get('ack',op=='ack')
        packet=(seq,num,ack)
        if op=='send':
            verify_draw(plan,row)
            check(packet not in attempts,'Repeated attempt ID')
            if ack:
                check((seq,num,False) in attempts and not row['bytes'],'Bad ACK send')
            elif num==1:
                check(seq==len(original_issued)+1,'Skipped issued ID')
                original_issued.add(seq)
            else:
                check(attempts[seq,1,False]['bytes']==row['bytes'],'Retry size changed')
            attempts[packet]=row
            continue
        check(packet in attempts,'Packet without send')
        send=attempts[packet]
        if op in ('drop','ack','receive','duplicate'):
            check(packet not in seen,'Arrival counted twice')
            seen[packet]=op
        if op=='drop':
            why=verify_cause(plan,row,send)
            losses[why+('_ack' if ack else '_data')]+=1
            drops.add(packet)
            if not ack and num==1:
                original_lost.add(seq)
            continue
        check(not send['selected'] and packet not in drops,'Discarded packet was processed')
        if op=='ack':
            check(seq not in acked and seq in received,'Unexpected acknowledgement')
            acked[seq]=row['ms']
        elif op=='receive':
            check(seq not in received,'Received a unique ID twice')
            check(row['out_of_order']==(seq!=len(delivered)+1),'Incorrect reorder flag')
            received[seq]=row
        elif op=='duplicate':
            check(seq in received,'Duplicate with no first arrival')
            duplicates+=1
        elif op=='deliver':
            check(seq==len(delivered)+1,'Release order violated')
            check(received[seq]['attempt']==num,'Release does not match first valid arrival')
            check(row['bytes']==send['bytes'] and 0<=row['wait_ms']<=row['ms'],'Bad release fields')
            if delivered:
                check(delivered[-1]['message']<=row['message']<=delivered[-1]['message']+1,'Frame jump')
            delivered.append(row)
        else:
            raise ValueError('Unexpected event '+op)
    check(summary is not None,'No closed direction summary. Stop the link normally before analyzing.')
    calculated=dict(issued=len(original_issued),delivered=len(delivered),
        bytes=sum(r['bytes'] for r in delivered),duplicates=duplicates,
        data_drops=sum(not item[2] for item in drops),ack_drops=sum(item[2] for item in drops),
        received_data=sum(not item[2] for item in seen),unacked=len(original_issued)-len(acked),
        retries=sum(retries.values()),fast=retries['gap'])
    for k,v in calculated.items():
        check(summary[k]==v,'Counter mismatch on '+k)
    check(summary['received_data']<=summary['sent_data']<=len(original_issued)+sum(retries.values()),
          'Invalid data dispatch counts')
    check(summary['ack_drops']+len(acked)<=summary['received_ack']<=summary['sent_ack'],
          'Invalid ACK dispatch counts')
    total=summary['received_data']
    release=[r['ms'] for r in delivered]
    gaps=[b['t']-a['t'] for a,b in zip(delivered,delivered[1:])]
    peak=max(delivered,key=lambda r:r['ms']) if delivered else None
    return {**{k:v for k,v in summary.items() if k not in ('event','t')},
        'loss_by_cause':dict(sorted(losses.items())),
        'observed_data_drop_pct':round(100*summary['data_drops']/total,4) if total else None,
        'first_data_drops':len(original_lost),'recovered_first_drops':sum(i<=len(delivered) for i in original_lost),
        'out_of_order':sum(r['out_of_order'] for r in received.values()),
        'receiver_backlog_at_end':len(received)-len(delivered),
        'unreleased_at_end':len(original_issued)-len(delivered),
        'delay_ms':quantiles(release),'reorder_wait_ms':quantiles([r['wait_ms'] for r in delivered]),
        'ack_ms':quantiles(acked.values()),'release_gap_ms':quantiles(gaps),
        'slowest_delivery':peak}


def analyze(path):
    path=Path(path)
    opener=gzip.open if path.suffix=='.gz' else open
    grouped=defaultdict(list)
    started=finished=None
    active=set()
    opened=set()
    endings=[]
    previous=-1
    with opener(path,'rt') as fp:
        for raw in fp:
            r=json.loads(raw)
            check(r['t']>=previous,'Nonmonotonic event clock')
            previous=r['t']
            kind=r['event']
            if kind=='start':
                check(started is None,'Repeated start')
                started=r
            elif kind=='open':
                check(r['flow'] not in opened,'Flow already opened')
                opened.add(r['flow'])
                active.add(r['flow'])
            elif kind=='end':
                endings.append(r)
            elif kind=='close':
                active.remove(r['flow'])
            elif kind=='stop':
                finished=r
            elif 'direction' in r:
                check(r['flow'] in active,'Traffic outside active connection')
                grouped[(r['flow'],r['direction'])].append(r)
            else:
                raise ValueError('Unknown trace row')
    check(started and finished and not active,'Stop link normally before analyzing')
    check(len(opened)==finished['flows'] and len(grouped)==2*len(opened),'Flow count mismatch')
    return {'config':started,'flows':len(opened),'end_events':endings,
            'directions':[audit_direction(started,grouped[k]) for k in sorted(grouped)]}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('trace',type=Path)
    print(json.dumps(analyze(parser.parse_args().trace),indent=2))
