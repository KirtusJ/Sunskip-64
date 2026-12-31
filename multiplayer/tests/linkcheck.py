"""Re-evaluate the supplied Sunskip link record, without importing its emitter."""
import statistics
from collections import Counter


def check(log,flow=1,flows=1):
    plan=log[0]
    assert plan['event']=='start' and log[-1]['event']=='stop' and log[-1]['flows']==flows
    result={}
    for name in ['up','down']:
        rows=[r for r in log if r.get('direction')==name and r.get('flow')==flow]
        summary=rows[-1]
        assert summary['event']=='summary'
        scheduled={}; landed=set(); releases=[]; arrivals={}; timings=[]; lag=[]; transport=[]; data_loss=[]; ack_loss=[]
        for e in rows[:-1]:
            k=e['event']; seq=e['seq']; n=e['attempt']; clock=e['t']
            if k=='retry':continue
            is_ack=e.get('ack',k=='ack')
            key=(seq,n,is_ack)
            if k=='send':
                assert key not in scheduled
                scheduled[key]=e
                assert abs(e['delay_ms']-plan['rtt']/2)<=plan['jitter']+.001
            elif k in ('drop','receive','duplicate','ack'):
                assert key in scheduled and key not in landed
                landed.add(key)
                target=scheduled[key]
                assert (k=='drop')==target['selected']
                if k=='drop':
                    (ack_loss if is_ack else data_loss).append(seq)
                if k=='receive':
                    assert seq not in arrivals
                    arrivals[seq]=(clock,n)
                if not is_ack:
                    elapsed=clock-target['t']
                    timings.append(elapsed)
                    assert elapsed+.25>=target['delay_ms'],(elapsed,target)
            elif k=='deliver':
                assert seq==len(releases)+1 and arrivals[seq][1]==n
                delayed=clock-arrivals[seq][0]
                # The recorder timestamps receipt after scheduling the reverse ACK.
                # A pre-empted callback can therefore make the logged interval short.
                assert delayed>=0 and 0<=e['wait_ms']<=e['ms']
                assert scheduled[seq,n,False]['bytes']==e['bytes']
                assert scheduled[seq,n,False]['selected']==False
                releases.append(e)
                lag.append(e['wait_ms']);transport.append(e['ms'])
            else:raise ValueError(k)
        assert summary['delivered']==len(releases)==summary['issued']
        assert len(data_loss)==summary['data_drops']
        assert len(ack_loss)==summary['ack_drops']
        assert len(timings)==summary['received_data']
        assert sum(e['event']=='retry' for e in rows[:-1])==summary['retries']
        # Selected losses at receiver are counted separately from all attempts
        # at sender. Missing final transport ACKs can still be in flight on close.
        result[name]=dict(data_received_including_retries=len(timings),data_discards=len(data_loss),
            ack_discards=len(ack_loss),ordered_releases=len(releases),retries=summary['retries'],
            late_duplicates=summary['duplicates'],unacked_at_close=summary['unacked'],
            attempt_time_ms_min_med_max=[round(f(timings),3) for f in (min,statistics.median,max)],
            max_in_order_release_ms=max(transport),max_wait_after_receipt_ms=max(lag),
            releases_waiting_over_20ms=sum(t>20 for t in lag),
            first_attempt_discards=sum(e['event']=='drop' and e['attempt']==1 and not e['ack'] for e in rows[:-1]),
            controls=[(r['seq'],r['ms'],r['attempt']) for r in releases if name=='up' and r['bytes']==14])
    return result
