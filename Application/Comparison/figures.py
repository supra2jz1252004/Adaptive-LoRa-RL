"""Reproducible research figures using bundled ReportLab; no project dependency install."""
import argparse,hashlib,json,platform
from pathlib import Path

def make_figures(input_path,output):
    import reportlab
    from reportlab.graphics.shapes import Drawing,String,Line,Rect
    from reportlab.graphics.charts.lineplots import ScatterPlot,LinePlot
    from reportlab.graphics.charts.barcharts import HorizontalBarChart
    from reportlab.graphics.widgets.markers import makeMarker
    from reportlab.graphics import renderSVG
    from reportlab.lib import colors
    data=json.loads(Path(input_path).read_text(encoding='utf-8'));rows=data['primary'];out=Path(output);out.mkdir(parents=True,exist_ok=True)
    names=['#1','#27','#63','#66','Rule','Q','DCTS','UCB'];palette=['#777777','#147D64','#9F6300','#C44830','#395A99','#785BB4','#007E98','#9B687D']
    sha=lambda raw:hashlib.sha256(raw).hexdigest();input_sha=sha(Path(input_path).read_bytes());files={}
    def base(title,subtitle):
        d=Drawing(820,500);d.add(Rect(0,0,820,500,fillColor=colors.white,strokeColor=None));d.add(String(35,468,title,fontName='Helvetica-Bold',fontSize=19,fillColor=colors.HexColor('#182D42')))
        d.add(String(35,444,'SIMULATED - NOT PHYSICAL MEASUREMENT',fontName='Helvetica-Bold',fontSize=11,fillColor=colors.HexColor('#A53327')))
        d.add(String(35,424,subtitle,fontSize=10,fillColor=colors.HexColor('#405368')))
        d.add(String(35,18,'Phase7 / analysis0.7.0 | Frozen TEST reused | Figure input '+input_sha[:12],fontSize=9,fillColor=colors.HexColor('#566677')))
        return d
    def save(name,d):
        raw=renderSVG.drawToString(d).encode('utf-8');p=out/name
        if p.exists() and p.read_bytes()!=raw:raise ValueError('Existing figure differs: '+name)
        p.write_bytes(raw);files[name]=sha(raw)
    def scatter(name,title,field,ylabel,low,high):
        d=base(title,'Eight frozen primary controllers; 12 paired sessions and 4320 attempts each. No confidence claim.')
        c=ScatterPlot();c.x=80;c.y=90;c.width=650;c.height=295;c.data=[[(r['mean_airtime_ms'],r[field]*100)] for r in rows]
        c.xLabel='';c.yLabel='';c.lineLabelFormat=None
        c.xValueAxis.valueMin=0;c.xValueAxis.valueMax=2500;c.xValueAxis.valueStep=500
        c.yValueAxis.valueMin=low;c.yValueAxis.valueMax=high;c.yValueAxis.valueStep=10
        for i,color in enumerate(palette):
            c.lines[i].symbol=makeMarker('FilledCircle');c.lines[i].symbol.size=8;c.lines[i].symbol.fillColor=colors.HexColor(color);c.lines[i].symbol.strokeColor=colors.HexColor(color)
        d.add(c);d.add(String(270,53,'Mean theoretical airtime per attempt (ms)',fontSize=11));d.add(String(42,398,ylabel,fontSize=11))
        offsets=[(-16,-17),(8,-16),(9,7),(9,7),(10,7),(8,8),(5,7),(-15,10)]
        for r,n,(dx,dy),color in zip(rows,names,offsets,palette):
            x=80+r['mean_airtime_ms']/2500*650;y=90+(r[field]*100-low)/(high-low)*295
            d.add(String(x+dx,y+dy,n,fontName='Helvetica-Bold',fontSize=11,fillColor=colors.HexColor(color)))
        save(name,d)
    def bar(name,title,field,xlabel,multiplier,maximum):
        d=base(title,'Same primary configurations and shared frozen TEST tapes. All forced outages remain included.')
        c=HorizontalBarChart();c.x=105;c.y=87;c.width=610;c.height=310;c.data=[[r[field]*multiplier for r in rows]]
        c.categoryAxis.categoryNames=names;c.categoryAxis.labels.fontSize=11;c.valueAxis.valueMin=0;c.valueAxis.valueMax=maximum;c.valueAxis.valueStep=maximum/5
        c.barLabels.nudge=8;c.barLabels.fontSize=10;c.barLabelFormat='%.2f';c.bars.strokeColor=None
        for i,color in enumerate(palette):c.bars[(0,i)].fillColor=colors.HexColor(color)
        d.add(c);d.add(String(240,52,xlabel,fontSize=11));save(name,d)
    scatter('pdr_airtime.svg','Packet delivery versus theoretical airtime','pdr','Aggregate PDR (%)',40,80)
    scatter('target_airtime.svg','Target-window success versus theoretical airtime','target_fraction','Windows meeting 90% observed PDR (%)',20,70)
    bar('target_windows.svg','Observed target-window success','target_fraction','Windows with observed PDR >=90% (%)',100,65)
    bar('switching_frequency.svg','Configuration changes during frozen TEST','switches_per_session','Applied switches per 360-attempt session',1,40)
    d=base('DCTS retained evidence and feasibility','Primary lambda .98: 198/288 cells ever updated; effective evidence retained across all cells = 50.')
    c=LinePlot();c.x=80;c.y=115;c.width=650;c.height=260;c.data=[list(enumerate(data['sorted_primary_dcts_evidence'],1)),[(1,3),(288,3)]]
    c.xValueAxis.valueMin=1;c.xValueAxis.valueMax=288;c.xValueAxis.valueStep=48;c.yValueAxis.valueMin=0;c.yValueAxis.valueMax=6;c.yValueAxis.valueStep=1
    c.lines[0].strokeColor=colors.HexColor('#007E98');c.lines[0].strokeWidth=2;c.lines[1].strokeColor=colors.HexColor('#A53327');c.lines[1].strokeDashArray=[4,4]
    d.add(c);d.add(String(80,389,'Effective observations per cell (sorted descending)',fontSize=11));d.add(String(270,83,'Posterior cell rank (288 cells)',fontSize=11))
    d.add(String(340,255,'Evidence gate = 3; mean must also be >=.90',fontSize=10,fillColor=colors.HexColor('#A53327')))
    d.add(String(80,54,'0 / 288 feasible cells. Maximum posterior mean = '+format(data['dcts_support']['posterior_mean']['maximum'],'.4f')+'. Ever visited does not mean currently supported.',fontName='Helvetica-Bold',fontSize=10))
    save('dcts_evidence.svg',d)
    manifest=dict(provenance='SIMULATED',notice='SIMULATED - NOT PHYSICAL MEASUREMENT',analysis_version='0.7.0',input_sha256=input_sha,
        source_sha256=sha(Path(__file__).read_bytes()),artifact_sha256=files,environment=dict(python=platform.python_version(),reportlab=reportlab.Version,renderer='ReportLab SVG'),
        statistical_confidence_claim=False,physical_measurement=False)
    raw=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode();p=out/'figure_manifest.json'
    if p.exists() and p.read_bytes()!=raw:raise ValueError('Existing figure manifest differs')
    p.write_bytes(raw);print(json.dumps(dict(figures=len(files),manifest=str(p))))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',required=True);p.add_argument('--output',required=True);a=p.parse_args();make_figures(a.input,a.output)
