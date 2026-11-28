"""Industrial terminal presentation. Processing algorithms live in main.py."""
import json
import os
import shutil
import sys
import time
from collections import Counter, deque

from rich.cells import cell_len
from rich.console import Console, Group
from rich.live import Live
from rich.padding import Padding
from rich.prompt import Prompt
from rich.text import Text
from rich.theme import Theme

PRIMARY = '#FFB800'
BACKGROUND = '#141414'
SURFACE = '#292929'
SURFACE_ALT = '#353535'
SURFACE_ACTIVE = '#424242'
TEXT_PRIMARY = '#F5F5F5'
TEXT_SECONDARY = '#D4D4D4'
TEXT_MUTED = '#A3A3A3'
SUCCESS = '#B5E853'
WARNING = PRIMARY
ERROR = '#FF4545'
THEME = Theme({'primary': PRIMARY, 'accent': TEXT_SECONDARY, 'success': SUCCESS,
               'warning': WARNING, 'error': ERROR, 'muted': TEXT_MUTED})
GLYPHS = {
    'S': ('█████','██   ','█████','   ██','█████'),
    'T': ('█████','  █  ','  █  ','  █  ','  █  '),
    'R': ('████ ','█   █','████ ','█  █ ','█   █'),
    'A': (' ███ ','█   █','█████','█   █','█   █'),
    'Y': ('█   █',' █ █ ','  █  ','  █  ','  █  '),
}
MENU = [
    ('1','Convert ZIP','Convert selected strings to arrays'),
    ('2','Inspect ZIP','Check files and archive integrity'),
    ('3','Settings','View the current string selection'),
    ('4','Help and about','Find usage instructions and version details'),
    ('5','Extract strings','Save detected strings as JSON'),
    ('6','Find UI strings','Find text for manual review'),
    ('0','Exit','Close the current session'),
]


def width_of(s):
    return cell_len(s)


def safe(value):
    return Text(''.join(c if c == '\n' or (ord(c) >= 32 and ord(c) != 127 and not 128 <= ord(c) <= 159) else '?' for c in str(value)))


class Terminal:
    def __init__(self, stream=None, no_color=False, no_animation=False, quiet=False):
        self.stream = stream or sys.stderr
        self.quiet = quiet
        self.console = Console(file=self.stream, theme=THEME, markup=False, highlight=False,
                               no_color=no_color or 'NO_COLOR' in os.environ)
        self.animate = self.console.is_terminal and not no_animation and not quiet
        self.ascii = os.environ.get('TERM') == 'dumb' or 'ASCII_ONLY' in os.environ
        self.events = deque(maxlen=5)
        self.fields = {}
        self.live = None
        self.step = 0
        self.last = 0
        self.eta = None
        self.metrics = (0,0,0,0.,0.,0.)
        self.counts = Counter()
        self.current = ''
        self.version = '5.3.0'
        self.operation = 'Workspace'

    def dimensions(self):
        size = shutil.get_terminal_size((80,24))
        return max(1, size.columns), getattr(size, 'lines', 24)

    def columns(self):
        return max(1, min(104, self.dimensions()[0] - 2 * self.margin()))

    def margin(self):
        width = self.dimensions()[0]
        return 2 if width >= 48 else 1 if width >= 28 else 0

    def frame(self, obj):
        width = self.dimensions()[0]
        left = max(self.margin(), (width-self.columns())//2)
        right = max(0, width-left-self.columns())
        return Padding(obj, (0,right,0,left), expand=False)

    def emit(self, obj):
        if not self.quiet:
            self.console.width = self.dimensions()[0]
            self.console.print(self.frame(obj))

    def blank(self, rows=1):
        for _ in range(rows):
            self.emit(Text(' '))

    def surface(self, value, bg=SURFACE, fg=TEXT_PRIMARY, bold=False, width=None, pad=2):
        width = self.columns() if width is None else max(1, width)
        pad = min(pad, max(0, (width-1)//2))
        style = f'{fg} on {bg}' + (' bold' if bold else '')
        source = value.copy() if isinstance(value, Text) else safe(value)
        source.stylize_before(style)
        lines = source.wrap(self.console, max(1,width-2*pad), overflow='fold')
        result = Text()
        for index, line in enumerate(lines):
            if index:
                result.append('\n')
            result.append(' '*pad, style)
            result.append(line)
            result.append(' '*max(0,width-pad-cell_len(line.plain)), style)
        return result

    def center(self, value, style=''):
        value = Text(value, style=style) if isinstance(value, str) else value
        value.align('center', self.columns())
        return value

    def section(self, title, number=''):
        heading = Text()
        if number:
            heading.append(number+'  ', style=f'bold {PRIMARY}')
        heading.append(title.upper(), style=f'bold {TEXT_PRIMARY}')
        return heading

    def grid(self, rows):
        # Label/value blocks remain readable when paths occupy several lines.
        items = []
        for key, value in rows:
            items.append(self.surface(Text.assemble((str(key).upper()+'\n', TEXT_MUTED), (str(value), f'bold {TEXT_PRIMARY}'))))
        return Group(*items)

    def banner(self, version):
        self.version = version
        self.blank()
        title = 'BMA STRAY'
        version_text = 'V'+version
        gap = self.columns()-4-cell_len(title)-cell_len(version_text)
        header = title+' '*max(1,gap)+version_text if gap>=1 else title+' '+version_text
        self.emit(self.surface(header, PRIMARY, BACKGROUND, True))
        self.blank()
        if self.operation != 'Workspace':
            return
        width, height = self.columns(), self.dimensions()[1]
        if height >= 34 and width >= 29 and not self.ascii:
            scale = max(1,min(3,int((width*.82-4)//25)))
            for index in range(5):
                line = ' '.join(''.join(c*scale for c in GLYPHS[g][index]) for g in 'STRAY')
                self.emit(self.center(line, f'bold {PRIMARY}'))
        else:
            self.emit(self.center('S T R A Y', f'bold {PRIMARY}'))
        self.blank()
        self.emit(self.center('STRING TO ARRAY', f'bold {TEXT_PRIMARY}'))
        if width >= 42 and height >= 42:
            self.emit(self.center('Convert strings in Smali archives', TEXT_MUTED))
        self.blank()
        strip = Text.assemble(('Ready', f'bold {SUCCESS}'), ('   ZIP converter', TEXT_SECONDARY))
        self.emit(self.surface(strip, SURFACE_ALT))

    def clear(self):
        self.finish()
        if self.console.is_terminal and not self.quiet:
            self.console.clear(home=True)
            self.console.file.write('\x1b[3J')
            self.console.file.flush()

    def ask(self, label):
        if not self.quiet:
            self.blank()
        prompt = Text(' '*self.margin())
        prompt.append(' '+label+' ', style=f'bold {BACKGROUND} on {PRIMARY}')
        return Prompt.ask(prompt, console=self.console).strip()

    def pause(self):
        self.blank()
        self.emit(self.surface('Press Enter to return to the main menu.', SURFACE_ACTIVE, TEXT_PRIMARY, True))
        Prompt.ask(Text(' '*self.margin()+'Continue', style='primary'), console=self.console, default='', show_default=False)

    def menu_row(self, n, title, desc, spacious):
        accent = ERROR if n == '0' else PRIMARY
        header = Text.assemble((f' {n} ', f'bold {BACKGROUND} on {accent}'), ('  '+title.upper(), f'bold {ERROR if n=="0" else TEXT_PRIMARY}'))
        short = {'1':'Convert selected strings', '2':'Check archive integrity',
                 '3':'View string selection', '4':'Get help and version info',
                 '5':'Save strings as JSON', '6':'Find text for review',
                 '0':'Close the application'}
        if self.columns() < 48:
            desc = short[n]
        description = Text('     '+desc, style=TEXT_SECONDARY)
        if self.columns()<36:
            description = Text(desc, style=TEXT_SECONDARY)
        value = Text()
        if spacious:
            value.append(' \n')
        value.append(header)
        value.append('\n')
        value.append(description)
        if spacious:
            value.append('\n ')
        return self.surface(value, pad=2 if self.columns()>=36 else 1)

    def menu(self):
        height = self.dimensions()[1]
        self.blank(2 if height>=65 else 1)
        self.emit(self.section('Main menu'))
        if height>=42:
            self.emit(Text('Choose an operation.', style=TEXT_MUTED))
        self.blank()
        for index,(n,title,desc) in enumerate(MENU):
            if index and height>=36:
                self.blank(2 if n=='0' and height>=65 else 1)
            self.emit(self.menu_row(n,title,desc,height>=65))
        self.blank(2 if height>=65 else 1)
        self.emit(Text('Enter a number from 0 to 6.', style=TEXT_SECONDARY))
        self.emit(Text('Press Ctrl+C to cancel.', style=TEXT_MUTED))
        if height>=42:
            self.blank()
            self.emit(Text('Made by Berry Mod Apk', style=TEXT_MUTED))
        return self.ask('Select a menu')

    def details(self, title, rows):
        self.blank()
        self.emit(self.section(title))
        self.blank()
        self.emit(self.grid(rows))

    def prompt(self):
        self.emit(self.section(self.operation))
        self.blank()
        self.emit(self.surface('Choose a ZIP archive', SURFACE_ALT, TEXT_PRIMARY, True))
        self.blank()
        self.emit(safe('Enter the path to your Smali ZIP file. Paths with spaces are supported.'))
        self.blank()
        self.emit(self.surface('Example path\n/sdcard/Download/Dialog.zip'))
        self.blank()
        self.emit(Text('Ctrl+C cancels the session.',style=TEXT_MUTED))
        return self.ask('ZIP file path')

    def line(self,s='',role=None):
        value=safe(s)
        if role: value.stylize(role)
        self.emit(value)

    def rule(self):
        pass

    def field(self,label,value):
        self.fields[label]=value
        if label=='SAVED TO':
            self.details('Saved files',[(k,self.fields[k]) for k in ('INPUT BYTES','OUTPUT BYTES','SAVED TO') if k in self.fields])

    def event(self,kind,label):
        self.events.append((time.strftime('%H:%M:%S'),kind,label))

    def workflow(self):
        line=Text()
        labels=('Prepare','Convert','Validate') if self.columns()>=32 else ('Prep','Work','Check')
        for i,label in enumerate(labels,1):
            if i>1: line.append(' ')
            bg=SUCCESS if i<self.step else PRIMARY if i==self.step else SURFACE_ALT
            fg=BACKGROUND if i<=self.step else TEXT_SECONDARY
            line.append(' '+label.upper()+' ',style=f'bold {fg} on {bg}')
        return line

    def stage(self,n,label):
        self.step=n
        self.event('WORK',label)
        if n==1:
            self.counts.clear()
            self.current=''
            self.clear()
            if self.animate:
                self.live=Live(self.frame(self.dashboard()),console=self.console,auto_refresh=False,transient=True,vertical_overflow='crop')
                self.live.start()
        if self.live:
            self.live.update(self.frame(self.dashboard()),refresh=True)
        elif n!=2:
            self.emit(Text(label,style='primary'))

    def metric_grid(self, metrics):
        width=self.columns()
        cols=3 if width>=72 else 2 if width>=30 else 1
        gap=2 if width>=36 else 1
        cell=(width-(cols-1)*gap)//cols
        rows=[]
        for i in range(0,len(metrics),cols):
            blocks=[]
            for label,value,accent in metrics[i:i+cols]:
                body=Text.assemble((' '+label+'\n',f'bold {TEXT_SECONDARY}'),(' '+str(value),f'bold {accent}'))
                blocks.append(self.surface(body,width=cell,pad=1).split('\n',allow_blank=True))
            height=max(len(x) for x in blocks)
            for j in range(height):
                row=Text()
                for k,block in enumerate(blocks):
                    if k: row.append(' '*gap)
                    row.append(block[j] if j<len(block) else Text(' '*cell,style=f'on {SURFACE}'))
                rows.append(row)
            if i+cols<len(metrics): rows.append(Text(''))
        return Group(*rows)

    def dashboard(self):
        i,total,count,elapsed,rate,eta=self.metrics
        pct=min(1,max(0,i/max(total,1)))
        width=self.columns()
        length=max(1,width)
        bar=Text()
        done=round(pct*length)
        bar.append(('#' if self.ascii else '█')*done,style=f'{PRIMARY} on {PRIMARY}')
        bar.append(('-' if self.ascii else '░')*(length-done),style=f'{TEXT_MUTED} on {SURFACE_ALT}')
        metrics=[('FILES',f'{i} of {total}',TEXT_PRIMARY),('FILES PER SEC',f'{rate:.1f}',TEXT_PRIMARY),('ELAPSED',f'{elapsed:.2f}s',TEXT_PRIMARY),('ETA',f'{eta:.2f}s' if rate else '--',TEXT_PRIMARY),('CONVERTED',str(self.counts['SUCCESS']+self.counts['REUSED']),SUCCESS),('SKIPPED',str(self.counts['SKIPPED']),WARNING),('FAILED',str(self.counts['FAILED']),ERROR)]
        height=self.dimensions()[1]
        feed=[]
        for stamp,kind,label in list(self.events)[-max(1,min(5,(height-15)//7)):]:
            accent=ERROR if kind=='FAIL' else SUCCESS if kind=='PASS' else PRIMARY if kind in ('WARN','SKIP','WORK') else TEXT_SECONDARY
            feed.append(Text.assemble((kind.ljust(5)+' ',f'bold {BACKGROUND} on {accent}'),(' '+stamp+' ',TEXT_MUTED),(safe(label).plain,TEXT_PRIMARY)))
        # Keep the active dashboard compact on short screens; the full log is independent.
        compact=height<34
        items=[self.surface('Processing archive',PRIMARY,BACKGROUND,True),Text(''),self.workflow(),Text(''),Text(f'{pct*100:.1f}% complete',style='bold primary'),bar,Text('')]
        items.append(self.metric_grid(metrics))
        if not compact:
            items.extend([Text(''),safe(self.current),self.section('Activity stream'),*feed])
        items.append(Text('Press Ctrl+C to cancel.',style=TEXT_MUTED))
        return Group(*items)

    def progress(self,i,total,count,start):
        now=time.monotonic()
        elapsed=max(now-start,1e-6)
        rate=i/elapsed
        raw=(total-i)/rate if rate else 0
        self.eta=raw if self.eta is None else .3*raw+.7*self.eta
        self.metrics=(i,total,count,elapsed,rate,0 if i==total else self.eta)
        if self.quiet or (i!=total and now-self.last<.125): return
        self.last=now
        self.event('SCAN',f'{i} of {total} files processed')
        if self.live:
            self.console.width=self.dimensions()[0]
            self.live.update(self.frame(self.dashboard()),refresh=True)
        elif i==total:
            self.emit(self.dashboard())

    def conversion_event(self,event):
        status=event['status']
        self.counts[status]+=1
        self.current=event['file']
        self.event({'SUCCESS':'PASS','REUSED':'PASS','SKIPPED':'SKIP','FAILED':'FAIL'}[status],json.dumps(event['string'],ensure_ascii=True)[:100])

    def finish(self):
        if self.live:
            live,self.live=self.live,None
            live.stop()

    def summary(self,files,changed,total,elapsed,remaining=0):
        self.finish()
        self.blank()
        title = 'Selected strings remain' if remaining else 'CONVERSION COMPLETE' if total else 'No strings changed'
        self.emit(self.surface(title, WARNING if remaining or not total else SUCCESS, BACKGROUND, True))
        self.blank()
        self.emit(self.metric_grid([('SCANNED',files,TEXT_PRIMARY),('CHANGED',changed,SUCCESS),('UNCHANGED',files-changed,TEXT_PRIMARY),('STRINGS',total,PRIMARY),('DURATION',f'{elapsed:.2f}s',TEXT_PRIMARY)]))
        self.blank()
        self.line('Assemble the output and test it on Android.','muted')

    def error(self,message):
        self.finish()
        self.clear()
        self.blank()
        self.emit(self.surface('OPERATION FAILED',ERROR,BACKGROUND,True))
        self.blank()
        self.emit(safe(message))
        self.blank()
        self.line('Check the ZIP file path, settings and storage access. Run with --debug for details.','muted')
