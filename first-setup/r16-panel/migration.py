# R16-only in-place migration. The normal Fluidd, API and UI update paths
# remain untouched. This block is embedded in the U29/U30 workers.
R16_BASE=DATA/'K1Max-CFSC-Release'
R16_CAL=DATA/'GuppyScreen-CFS-C-Calibrator'
R16_CFG=DATA/'printer_data/config'
R16_NATIVE=Path('/usr/share/klipper/klippy/extras')
R16_SERVICE='/etc/appetc/init.d/CS55klipper_service'
R16_PATHS=dict(UI_FILES, **{
    'cfsc_calibration.py':R16_CAL/'cfsc_calibration.py',
    '70_wipe_purge.cfg':R16_CFG/'k1_macro_pack/70_wipe_purge.cfg',
    'setup-wizard.py':UI_BASE/'setup-wizard.py',
    'box.cfg':R16_CFG/'box.cfg',
})
R16_WIPE='70_wipe_purge.cfg'
# Deliberately invalid config, present only while Klipper is stopped and a
# multi-file transaction is incomplete. A reboot cannot run mixed payloads.
R16_GUARD=b'[alliance_r16_update_incomplete\n'
R16_GUARD_HASH=sha_bytes(R16_GUARD)
R16_STATIC=@STATIC@
R16_WORKER_NEW=@WORKER_NEW@
R16_PACKAGE=set(R16_STATIC)|{"update-center.py"}
R16_NATIVE_HASHES={
    'gcode_macro_cmd.pyc':'39c48380b3ea4eee4c25d185a22bff8d616112009452b57f3eb628b9b1e3d64a',
    'prtouch_v3_wrapper.pyc':'5044ec028a155443071d5cfc77ea97ef7918a75edffef9977b10c43b96968118',
    'gcode_macro.pyc':'7d6eaf36ef6f368ed5a021c18ad09eb491a1f9fa492a691e380ded743ead0a37',
}
R16_MARK=b'# BEGIN KMAX MACRO PACK V1\n[include k1_macro_pack/*.cfg]\n# END KMAX MACRO PACK V1\n'
R16_NEW_CMDS={'KJ','KMAX_PURGE_MODE','KMAX_PURGE_ADAPTIVE','KMAX_PURGE_FIXED','NOZZLE_CLEAR'}
R16_NEW_SECTIONS={'gcode_macro kj','gcode_macro kmax_purge_mode','gcode_macro kmax_purge_adaptive',
                  'gcode_macro kmax_purge_fixed','gcode_macro _kmax_adaptive_purge','gcode_macro nozzle_clear'}

def r16_regular(p):
    # All destinations are fixed beneath /usr/data; no arbitrary paths.
    need(p.is_absolute() and DATA in p.parents, 'Unsafe R16 path')
    need(all(not q.is_symlink() for q in (p,*p.parents) if q!=Path('/')),
         'Symlink in R16 path: '+str(p))
    return regular(p)

def r16_hash(p):
    return sha(r16_regular(p))

def r16_journal():
    return STORE/'r16-migration.json'

def r16_record(rec,state):
    rec['state']=state
    atomic_json(r16_journal(),rec)

def r16_cut(raw):
    pattern=rb'(?im)^([ \t]*retrude_cut_material_length[ \t]*:[ \t]*)([0-9]+(?:\.[0-9]+)?)([ \t]*(?:[#;][^\r\n]*)?)(\r?)(?=\n|$)'
    m=list(re.finditer(pattern,raw))
    keys=re.findall(rb'(?im)^[ \t]*retrude_cut_material_length[ \t]*[:=]',raw)
    need(len(m)==len(keys)==1,'Cut length not unique')
    old=float(m[0].group(2))
    need(old in (35,40),'Expected R15 cut length 40 or approved 35 mm')
    return raw[:m[0].start(2)]+b'35'+raw[m[0].end(2):],old

def r16_native():
    # Reviewed R15/R16 July native driver and pressure-probe fingerprints.
    m=json_file(r16_regular(R16_BASE/'install.json'))
    native='e89ad4389eff0effe027bab22b7f02febbbfc02e578bc2ec3eb2dde6d7e46200'
    need(m.get('declared_firmware')=='1.0.0.27' and m.get('native_sha256')==native and
         r16_hash(R16_CAL/'native-box_control.pyc')==native,'Unsupported native firmware/controller')
    need(m.get('target')==str((R16_NATIVE/'box_control.pyc').resolve()) and
         m.get('wrapper_sha256')==r16_hash(R16_BASE/'box_control.pyc') and
         os.path.samefile(R16_NATIVE/'box_control.pyc',R16_BASE/'box_control.pyc'),
         'Expected active Alliance controller bind mount')
    for n,h in R16_NATIVE_HASHES.items():
        need(sha(regular(R16_NATIVE/n))==h,'Native module differs: '+n)
    need(r16_regular(R16_BASE/'enabled').is_file(),'Alliance release disabled')
    model=subprocess.check_output(['/usr/apps/usr/bin/x2000_get_sn_mac.sh','model'],
                                  stdin=subprocess.DEVNULL,timeout=5,text=True).strip()
    need(model in ('CR-K1 Max','GS-01'),'Unsupported printer model')
    need(r16_regular(R16_CFG/'printer.cfg').read_bytes().count(R16_MARK)==1,
         'Expected active Macro Pack include')

def r16_baseline():
    for n,v in R16_STATIC.items():
        allowed=(v['old'],v['new']) if n not in UI_FILES else (v['old'],)
        need(r16_hash(R16_PATHS[n]) in allowed,'Unsupported or edited R15 file: '+n)
    old=r16_regular(R16_PATHS['box.cfg']).read_bytes()
    r16_cut(old)
    r16_native()

def r16_status():
    names=('webhooks','print_stats','virtual_sdcard','pause_resume','idle_timeout',
           'box','cfs_calibration','cfs_tip_lab','extruder','heater_bed',
           'filament_switch_sensor%20filament_sensor','configfile','save_variables')
    return local_json('printer/objects/query?'+'&'.join(names))['status']

def r16_idle():
    idle()
    s=r16_status();b=s['box']
    need(s['webhooks']['state']=='ready' and s['print_stats']['state'] in
         ('standby','complete','cancelled') and not s['virtual_sdcard']['is_active']
         and not s['pause_resume']['is_paused'] and
         s['idle_timeout']['state'].lower() in ('idle','ready') and
         s['cfs_calibration']['running'] is False and s['cfs_tip_lab']['running'] is False,
         'Printer must be idle')
    need(b['enable']==1 and str(b['state']).lower() in ('connect','idle','ready') and
         str(b['cutter_state']).lower() in ('connect','idle','ready') and
         b.get('is_preloading') in (0,False,'0') and
         isinstance(b.get('preloading_nums'),dict) and
         all(v in (0,False,'0') for v in b['preloading_nums'].values()) and
         any(b.get('T%d'%i,{}).get('state')=='connect' for i in range(1,5)),
         'CFS-C must be connected and idle')
    need(b.get('cutter_filament_sensor') in (0,'0') and
         s['filament_switch_sensor filament_sensor']['filament_detected'] is False and
         all(b.get('T%d'%i,{}).get('five_way_sensor')==0 for i in range(1,5)
             if b.get('T%d'%i,{}).get('state')=='connect'),
         'Unload the filament path before upgrading')
    need(all(s[n]['target']==0 and s[n]['temperature']<=50 for n in ('extruder','heater_bed')),
         'Turn off heaters and let nozzle and bed cool to 50 C before restarting Klipper')
    need(not s['configfile'].get('save_config_pending') and
         isinstance(s['save_variables']['variables'],dict),
         'Save or discard pending printer config first')
    return s

def r16_preflight():
    r16_baseline()
    s=r16_idle()
    c=s['configfile'];settings=c['settings']
    for n,vals in {
        'stepper_x':{'position_min':-9.0,'position_max':306.5},
        'stepper_y':{'position_min':-2.0,'position_max':306.0},
        'stepper_z':{'position_max':305.0,'endstop_pin':'probe:z_virtual_endstop'},
        'filament_switch_sensor filament_sensor':{'switch_pin':'!PC15'},
        'prtouch_v3':{'x_offset':0.0,'y_offset':0.0},
        'printer':{'kinematics':'corexy'},
    }.items():
        need(n in settings and all(settings[n].get(k)==v for k,v in vals.items()),
             'Unaudited machine geometry: '+n)
    cfg_hash=r16_hash(R16_PATHS[R16_WIPE])
    cmds=set(local_json('printer/gcode/help'))
    sections={n.lower() for n in c['config']}
    if cfg_hash==R16_STATIC[R16_WIPE]['old']:
        need(not (R16_NEW_SECTIONS & sections) and not
             ((R16_NEW_CMDS-{'NOZZLE_CLEAR'}) & cmds) and
             '_KMAX_STOCK_NOZZLE_CLEAR' not in cmds,'Conflicting existing macros')
    else:
        need(R16_NEW_SECTIONS <= sections and R16_NEW_CMDS <= cmds,'R16 macros changed on disk but not active')
    need({'KMAX_START_WIPE','KMAX_START_PURGE','KMAX_WIPE_SAVE','CFS_CAL_RUN','CFS_TIP_RELOAD',
          'NOZZLE_CLEAR'} <= cmds,'Existing integration incomplete')
    _,cut=r16_cut(r16_regular(R16_PATHS['box.cfg']).read_bytes())
    need(float(settings['box']['retrude_cut_material_length'])==cut,
         'Active cut length differs from saved box.cfg; restart first')
    return s['save_variables']['variables']

def r16_validate(z):
    names=z.namelist()
    need(set(names)==R16_PACKAGE|{'r16-plan.json'} and len(names)==len(set(names)),
         'Unexpected R16 archive layout')
    for i in z.infolist():
        need(0<i.file_size<=UI_LIMIT and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG),
             'Invalid R16 archive member')
    need(z.getinfo('r16-plan.json').file_size<=16384,'Oversize R16 plan')
    p=json.loads(z.read('r16-plan.json'))
    plan=dict(R16_STATIC,**{'update-center.py':{'old':r16_hash(R16_PATHS['update-center.py']),
                                                'new':R16_WORKER_NEW}})
    need(p=={'schema':1,'product':'K1Max-CFS-C-Madman','release':'R16',
             'base_version':'U29','files':plan},'R16 plan differs from reviewed payload')
    for n,row in plan.items():
        need(zhash(z,z.getinfo(n))==row['new'],'R16 member changed: '+n)
    need(z.read('binary.sha256')==(R16_STATIC['guppyscreen']['new']+'  guppyscreen\n').encode(),
         'R16 screen checksum mismatch')
    return p['files']

def r16_processes():
    pids=[]
    for p in Path('/proc').iterdir():
        if not p.name.isdigit():continue
        try:args=(p/'cmdline').read_bytes().split(b'\0')
        except OSError:continue
        if any(a.rsplit(b'/',1)[-1] in (b'klippy.py',b'klippy.pyc')
               for a in args):pids.append(p.name)
    return pids

def r16_wait_stopped():
    for i in range(30):
        if not r16_processes():return
        time.sleep(1)
    raise RuntimeError('Klipper did not stop; no config files replaced')

def r16_service(action):
    need(action in ('start','stop'),'Unexpected service action')
    subprocess.check_call([R16_SERVICE,action],stdin=subprocess.DEVNULL,timeout=60)

def r16_stop_live(guarded=False):
    # Called before writes or recovery of a known interrupted transaction.
    # Never stop an active print. If no host process remains, no stop needed.
    if not r16_processes():
        need(not ui_running(),'Display active but Klipper process not found')
        return
    if guarded and r16_hash(R16_PATHS[R16_WIPE])==R16_GUARD_HASH:
        need(not ui_running(),'Display running during guarded recovery')
        r16_service('stop')
        r16_wait_stopped()
        return
    s=local_json('printer/objects/query?webhooks')['status']['webhooks']['state']
    if s=='ready':
        r16_idle()
        if ui_running():
            ui_stop(SimpleNamespace(idle=r16_idle))
        r16_idle()
    else:
        need(s in ('startup','shutdown','error'),'Unrecognized Klipper runtime state')
        need(not ui_running(),'Screen still running during failed Klipper start')
    r16_service('stop')
    r16_wait_stopped()

def r16_put(p,raw):
    need(not r16_processes(),'Klipper still running during R16 file replacement')
    st=r16_regular(p).stat()
    atomic(p,raw,stat.S_IMODE(st.st_mode),(st.st_uid,st.st_gid))

def r16_copy(src,p):
    # Stream binaries; avoid holding an 8.6 MiB screen twice in RAM.
    need(not r16_processes(),'Klipper still running during R16 file replacement')
    ui_replace(src,r16_regular(p))

def r16_runtime(expect_new,variables=None):
    for i in range(120):
        try:
            s=r16_idle()
            cmds=set(local_json('printer/gcode/help'))
            need(s['cfs_calibration']['factory_feed']==3 and
                 s['cfs_tip_lab']['lab_version']==3,'Calibration / Tip Lab not ready')
            if expect_new:
                need(R16_NEW_CMDS <= cmds and
                     next(v for k,v in s['configfile']['config'].items() if k.lower()=='gcode_macro nozzle_clear')['rename_existing']
                     =='_KMAX_STOCK_NOZZLE_CLEAR' and
                     float(s['configfile']['settings']['box']['retrude_cut_material_length'])==35,
                     'R16 commands or cut length not active')
            if variables is not None:
                need(s['save_variables']['variables']==variables,'Saved variables changed')
            return
        except Exception as e:
            last=str(e)
            if i%10==0:report('Waiting for verified Klipper/CFS-C: '+last)
            time.sleep(3)
    raise RuntimeError('Klipper/CFS-C readiness failed: '+last)

def r16_load_record():
    rec=json_file(r16_journal())
    need(rec.get('schema')==1 and rec.get('release')=='R16' and
         rec.get('state') in ('prepared','guarded','applying','committed','installed','restoring','restored'),
         'Unexpected R16 transaction')
    name=rec.get('backup','')
    need(re.fullmatch(r'r16-backup-[a-z0-9_]+',name),'Invalid R16 backup name')
    backup=STORE/name
    need(backup.is_dir() and not backup.is_symlink(),'R16 backup unavailable')
    rows=rec['files']
    need(set(rows)==set(R16_PATHS),'R16 backup file list differs')
    for n,row in rows.items():
        need(set(row)=={'old','new'} and all(re.fullmatch('[a-f0-9]{64}',h)
             for h in row.values()),'Invalid R16 hash record')
        need(r16_hash(backup/n)==row['old'],'R16 backup checksum differs: '+n)
        if n in R16_STATIC:
            spec=R16_STATIC[n]
            need(row['new']==spec['new'] and row['old'] in (spec['old'],spec['new']),
                 'Unexpected R16 backup baseline: '+n)
        if n=='update-center.py':
            need((VERSION=='U29' and row['new']==R16_WORKER_NEW)
                 or (VERSION=='U30' and row['new']==r16_hash(R16_PATHS[n])),
                 'Unexpected migration worker backup')
        if n=='box.cfg':
            new,_=r16_cut((backup/n).read_bytes())
            need(sha_bytes(new)==row['new'],'Unexpected R16 cut rollback')
        current=r16_hash(R16_PATHS[n])
        valid=(row['old'],row['new'],R16_GUARD_HASH) if n==R16_WIPE else (row['old'],row['new'])
        need(current in valid,'Later edit; refusing to overwrite '+n)
    return rec,backup

def r16_restore():
    rec,backup=r16_load_record()
    need(rec['state'] not in ('installed','restored'),'No interrupted R16 transaction')
    if rec['state']=='prepared' and all(r16_hash(dst)==rec['files'][n]['old'] for n,dst in R16_PATHS.items()):
        # Failure before first write: do not stop an active printer or rewrite files.
        if not r16_processes():
            r16_service('start')
            r16_runtime(False)
        if not ui_running():
            ui_start(SimpleNamespace(idle=r16_idle))
        r16_record(rec,'restored')
        report('R16 aborted before changing files.',busy=False,can_madman=False)
        return
    report('Restoring pre-update files...')
    # If the process is still running but API is unavailable, refuse to
    # guess its motion state. The durable backup remains available.
    r16_stop_live(guarded=True)
    need(not r16_processes(),'Klipper must be stopped for recovery')
    r16_record(rec,'restoring')
    r16_put(R16_PATHS[R16_WIPE],R16_GUARD)
    for n,dst in R16_PATHS.items():
        if n!=R16_WIPE:r16_copy(backup/n,dst)
    r16_copy(backup/R16_WIPE,R16_PATHS[R16_WIPE])
    need(all(r16_hash(dst)==rec['files'][n]['old'] for n,dst in R16_PATHS.items()),
         'R16 rollback hash mismatch')
    r16_service('start')
    r16_runtime(False)
    ui_start(SimpleNamespace(idle=r16_idle))
    r16_record(rec,'restored')
    report('R16 update rolled back; original files restored.',busy=False,can_madman=False)

def r16_apply(archive):
    j=r16_journal()
    if j.exists():
        need(json_file(j)['state'] in ('restored','installed'),'Interrupted R16 update; recovery required')
    variables=r16_preflight()
    need(len(r16_processes())==1 and ui_running(),'Expected one native Klipper and active display')
    need(shutil.disk_usage(str(STORE)).free>=32*1024*1024,'Need 32 MiB free for R16 backup and staging')
    backup=Path(tempfile.mkdtemp(prefix='r16-backup-',dir=str(STORE)))
    stage=Path(tempfile.mkdtemp(prefix='r16-stage-',dir=str(STORE)))
    rec=None
    try:
        with zipfile.ZipFile(archive) as z:
            plan=r16_validate(z)
            for n in R16_PACKAGE:
                with z.open(n) as src,(stage/n).open('xb') as out:
                    shutil.copyfileobj(src,out,65536);out.flush();os.fsync(out.fileno())
            box,_=r16_cut(r16_regular(R16_PATHS['box.cfg']).read_bytes())
            atomic(stage/'box.cfg',box)
        rows={}
        for n,dst in R16_PATHS.items():
            old=r16_hash(dst)
            if n in R16_STATIC:
                spec=R16_STATIC[n]
                allowed=(spec['old'],) if n in UI_FILES else (spec['old'],spec['new'])
                need(old in allowed,'R16 baseline changed: '+n)
            shutil.copyfile(dst,backup/n)
            with (backup/n).open('rb') as f:os.fsync(f.fileno())
            new=sha(stage/n)
            need(sha(backup/n)==old and (n not in plan or new==plan[n]['new']) and
                 (n!='update-center.py' or old==plan[n]['old']),
                 'R16 backup or stage mismatch')
            rows[n]={'old':old,'new':new}
        fsync_dir(backup);fsync_dir(stage);fsync_dir(STORE)
        need(r16_cut((backup/'box.cfg').read_bytes())[0]==(stage/'box.cfg').read_bytes(),
             'box.cfg changed during staging')
        # Stop before any payload writes. Recheck after staging.
        need(r16_preflight()==variables,'Saved settings changed during staging')
        need(all(r16_hash(dst)==rows[n]['old'] for n,dst in R16_PATHS.items()),
             'A destination changed during staging')
        rec={'schema':1,'release':'R16','backup':backup.name,'files':rows}
        r16_record(rec,'prepared')
        report('Installing R16; Klipper and the screen will restart.')
        r16_stop_live()
        need(not r16_processes(),'Klipper must be stopped')
        need(all(r16_hash(dst)==rows[n]['old'] for n,dst in R16_PATHS.items()),
             'A destination changed before commit')
        r16_record(rec,'guarded')
        r16_put(R16_PATHS[R16_WIPE],R16_GUARD)
        r16_record(rec,'applying')
        for n,dst in R16_PATHS.items():
            if n!=R16_WIPE:r16_copy(stage/n,dst)
        need(all(r16_hash(dst)==rows[n]['new'] for n,dst in R16_PATHS.items() if n!=R16_WIPE),
             'R16 payload readback mismatch')
        # Last write is the valid config; at this point all other files are
        # already durable and verified. No mixed version can boot past guard.
        r16_copy(stage/R16_WIPE,R16_PATHS[R16_WIPE])
        need(r16_hash(R16_PATHS[R16_WIPE])==rows[R16_WIPE]['new'],'R16 wipe config readback mismatch')
        r16_record(rec,'committed')
        r16_service('start')
        r16_runtime(True,variables)
        ui_start(SimpleNamespace(idle=r16_idle))
        r16_record(rec,'installed')
        report('R16 installed and verified. Saved profiles retained.',madman_installed='U30 / R16',
               madman_latest='U30',busy=False,can_madman=False,staged='')
    except Exception as e:
        if rec is not None:
            try:r16_restore()
            except Exception as rollback_error:
                report('R16 recovery required; backup '+backup.name+': '+str(rollback_error),
                       error=True,busy=False,can_madman=False)
                print('R16 recovery deferred:',rollback_error,file=sys.stderr)
        else:
            shutil.rmtree(backup)
        raise
    finally:
        shutil.rmtree(stage)

def r16_check():
    need(VERSION=='U29','Unexpected migration worker')
    if r16_journal().exists():
        need(json_file(r16_journal())['state']=='restored','Interrupted R16 migration: recover first')
    r16_baseline()
    rel=release(REPO,'U30')
    need(not rel.get('prerelease'),'R16 transport release not published')
    m,_=manifest_for(rel)
    need(m['base_version']=='U29','R16 transport base differs')
    return 'RC5.7.8','U30',True

def r16_stage(expected):
    need(VERSION=='U29' and expected=='U30','Only R16 U30 is supported by this bridge')
    r16_preflight()
    if r16_journal().exists():
        need(json_file(r16_journal())['state']=='restored','Interrupted R16 migration: recover first')
    rel=release(REPO,'U30')
    need(not rel.get('prerelease'),'R16 transport release not published')
    m,a=manifest_for(rel)
    need(m['base_version']=='U29','Unexpected R16 transport manifest')
    target=fetch_asset(a,STORE/m['asset'],lambda msg:report(msg))
    r16_apply(target)
