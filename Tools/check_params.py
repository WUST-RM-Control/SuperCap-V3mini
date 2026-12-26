# -*- coding: utf-8 -*-
"""
App/parameter.h 参数静态审计

编译器不会报"参数顺序错了"，但这些错误只会在台架上暴露。本脚本把
parameter.h 的宏解析出来，检查物理/逻辑约束与推导值，输出一张审计表。

运行：python Tools/check_params.py
"""
import io
import math
import re
import sys

SRC = 'App/parameter.h'
OUT = sys.stdout
sys.stdout = io.open('Tools/param_audit.txt', 'w', encoding='utf-8', newline='\n')


def load():
    txt = io.open(SRC, encoding='utf-8').read()
    # 去掉注释，避免注释里的内容被匹配
    txt = re.sub(r'/\*.*?\*/', '', txt, flags=re.S)
    txt = re.sub(r'//[^\n]*', '', txt)
    env = {}
    for line in txt.splitlines():
        m = re.match(r'\s*#define\s+([A-Za-z_]\w*)\s+(.+?)\s*$', line)
        if not m:
            continue
        name, expr = m.group(1), m.group(2)
        expr = expr.replace('f', '') if re.fullmatch(r'[\d.]+f', expr) else expr
        expr = re.sub(r'(\d)f\b', r'\1', expr)
        expr = re.sub(r'(\d)[uU]\b', r'\1', expr)
        try:
            env[name] = eval(expr, {'__builtins__': {}}, dict(env, **{'math': math}))
        except Exception:
            pass
    return env


P = load()

rows = []
fails = []


def chk(no, cond, title, detail):
    rows.append((no, 'PASS' if cond else 'FAIL', title, detail))
    if not cond:
        fails.append((no, title, detail))


def val(k):
    return P.get(k)


def near(a, b, tol):
    return abs(a - b) <= tol


# ---------------- 1. 电压四阈值必须严格递增 ----------------
v = [val('V_DIS_MIN'), val('V_CHG_MAX'), val('V_CHG_REGEN'), val('V_OV_TRIP'), val('V_HW_MAX')]
chk('A1', all(v[i] < v[i + 1] for i in range(4)),
    '电压阈值递增', ' '.join('%.2f' % x for x in v) + '  (V_DIS_MIN < V_CHG_MAX < V_CHG_REGEN < V_OV_TRIP < V_HW_MAX)')

# ---------------- 27. 电容组耐压取值合理 ----------------
# 所有电容侧阈值都由 CAP_V_MAX 派生；这里只拦"填错量级"（比如 2.65 或 265）。
chk('A27', 10.0 <= val('CAP_V_MAX') <= 40.0,
    'CAP_V_MAX 在合理区间（10~40 V）',
    'CAP_V_MAX=%.2f V -> V_CHG_MAX=%.2f / V_OV_TRIP=%.2f / V_HW_MAX=%.2f'
    % (val('CAP_V_MAX'), val('V_CHG_MAX'), val('V_OV_TRIP'), val('V_HW_MAX')))

# ---------------- 2. 放电 taper 与充电 taper 不重叠 ----------------
chk('A2', val('V_DIS_MIN') + val('V_TAP_DIS') < val('V_CHG_MAX') - val('V_TAP_CHG'),
    '充放 taper 不重叠',
    '放电收敛于 %.2fV，充电始于 %.2fV' % (val('V_DIS_MIN') + val('V_TAP_DIS'),
                                          val('V_CHG_MAX') - val('V_TAP_CHG')))

# ---------------- 3. 超压回差 < 与 regen 上限的间距 ----------------
gap = val('V_OV_TRIP') - val('V_CHG_REGEN')
chk('A3', gap > 0.05, 'regen 上限到 OVP 有裕量',
    'V_OV_TRIP − V_CHG_REGEN = %.2f V（应 > 0.05，否则贴阈值抖动）' % gap)

# ---------------- 4. 26.5 解锁点必须低于 OVP 释放点 ----------------
chk('A4', val('V_OV_UNLOCK') < val('V_OV_TRIP') - val('V_OV_HYST'),
    'hw_ov 解锁点低于 OVP 释放点',
    'V_OV_UNLOCK=%.2f < %.2f' % (val('V_OV_UNLOCK'), val('V_OV_TRIP') - val('V_OV_HYST')))

# ---------------- 5. 过流阈值落在传感器量程内 ----------------
# INA240 正摆幅：数据手册 vs VS+ 轨 典型 50 mV、最大 200 mV（@3.3 V 供电）
#   -> 保证能到 3.10 V，典型 3.25 V；4 mΩ x 20 V/V = 0.08 V/A
adc_full_a = (3.3 - 1.65) / (0.004 * 20)
ina_pos_typ = (3.25 - 1.65) / (0.004 * 20)
ina_pos_min = (3.10 - 1.65) / (0.004 * 20)
chk('A5', val('OC_TRIP_A') < ina_pos_min, '过流阈值低于 INA240 正摆幅 worst case',
    'OC=%.1fA < %.1fA（typ %.1fA，ADC 满量程 %.1fA）'
    % (val('OC_TRIP_A'), ina_pos_min, ina_pos_typ, adc_full_a))
chk('A6', val('I_B_MAX') * 1.09 <= val('OC_TRIP_A'), '电容电流限与过流阈值有 ≥9% 余量',
    'I_B_MAX=%.1fA x1.09=%.2f <= OC=%.1fA' % (val('I_B_MAX'), val('I_B_MAX') * 1.09,
                                              val('OC_TRIP_A')))

# ---------------- 7. 调制器裕量 ----------------
c1 = val('DMAX') - val('MOD_DH')
chk('A7', val('U_LIM') < val('MOD_DH') * 0.9, 'u 限幅小于调制器过渡区裕量',
    'U_LIM=%.3f，r=1 时裕量 = DH = %.3f' % (val('U_LIM'), val('MOD_DH')))
chk('A8', c1 > val('DMAX') - 0.2, 'r=1 处共同占空比不至于过低',
    'c(1) = %.3f' % c1)

# ---------------- 9. 电感电流上限覆盖电容电流上限 ----------------
# 用调制器算 25.5V 时的 D_B
r = val('V_CHG_MAX') / val('V_NOM')
d = 1.0 - abs(r - 1.0) / val('MOD_RB')
d = max(0.0, d)
c = val('DMAX') - val('MOD_DH') * d
w = min(1.0, max(0.0, (r - (1 - val('MOD_BLEND') / 2)) / val('MOD_BLEND')))
db = (1 - w) * c + w * (c / r)
il_need = val('I_B_MAX') / db
chk('A9', il_need < val('I_L_MAX'), 'I_L_MAX 覆盖 15A 电容电流对应的电感电流',
    'V_B=25.5V 时 D_B=%.4f -> I_L=%.2fA < I_L_MAX=%.1fA' % (db, il_need, val('I_L_MAX')))

# ---------------- 10. 电流环工作点 ----------------
# CUR_FC 是**实测整定**量（600/750/900 都是合法取值），所以不能再拿文档的理论值
# 硬比。这里只校验它落在"既够快又不会必然失稳"的区间里，并把实测稳定边界写进
# detail，避免有人照着模型算出的 1377Hz 往上调。
kp = 2 * math.pi * val('CUR_FC') * val('L_IND') / val('V_NOM')
ki = kp * 2 * math.pi * (val('CUR_FC') / 5.0)
fc = val('CUR_FC')
chk('A10', 300.0 <= fc <= 900.0, 'CUR_FC 落在实测可用区间',
    'CUR_FC=%.0fHz -> Kp=%.4e Ki=%.3f ；台架实测：600 干净；早先 750/900 的突发经查是 DMAX=0.95 自举充不满所致，已修'
    % (fc, kp, ki))

# ---------------- 11. 延时预算 ----------------
td_adc = (val('N_AVG') / 2) / val('F_SW')
td_ctrl = val('N_AVG') / val('F_SW')
td = td_adc + td_ctrl
fc_max = 35.0 / (360.0 * td)
chk('A11', val('CUR_FC') < fc_max, '电流环带宽不超过延时预算',
    'Td=%.1fus -> fc_max=%.0fHz, 取 %.0fHz' % (td * 1e6, fc_max, val('CUR_FC')))

# ---------------- 12. 缓冲能量阈值 ----------------
chk('A12', val('E_MIN') <= val('E_CRIT') < val('E_TGT') < val('E_MAX'),
    '缓冲能量阈值递增',
    '%.0f ≤ %.0f < %.0f < %.0f' % (val('E_MIN'), val('E_CRIT'), val('E_TGT'), val('E_MAX')))

# ---------------- 13. P_OVER 与限额 ----------------
chk('A13', 0 < val('P_OVER') <= 10, 'P_OVER 取值合理',
    'P_OVER=%.1f W（协议 Max_Referee_P 为 uint8，0-255W）' % val('P_OVER'))

# ---------------- 14. 倒灌限幅覆盖泄放功率 ----------------
dump_w = val('I_DUMP') * val('V_HW_MAX')
chk('A14', val('P_REV_MAX') > dump_w, 'P_REV_MAX 覆盖 1A 泄放功率',
    '泄放 %.1fW < P_REV_MAX %.1fW' % (dump_w, val('P_REV_MAX')))

# ---------------- 15. 预充电流不超规则 ----------------
chk('A15', val('I_PRE') < val('I_B_MAX'), '预充电流小于 15A 规则限',
    'I_PRE=%.1fA < I_B_MAX=%.1fA' % (val('I_PRE'), val('I_B_MAX')))

# ---------------- 16. 通信超时换算成 100Hz 计数为整数 ----------------
ticks = val('COMM_TIMEOUT_MS') / 10.0
chk('A16', abs(ticks - round(ticks)) < 0.01, '通信超时能被 100Hz 任务整除',
    '%d ms / 10 ms = %d 拍' % (val('COMM_TIMEOUT_MS'), ticks))

# ---------------- 17. 软件限流 / 跳闸阈值 ----------------
# 限流点先动作（压占空比），跳闸点兜在后面（限流压不住时才锁存关断）；
# 两者都必须落在 INA240 的保证量程内，否则削顶后读数到不了阈值。
chk('A17', val('I_LIM_RELEASE') < val('I_LIM_SOFT') < val('OC_TRIP_A') < ina_pos_min
            and 0 < val('U_LIM_BACK') < val('U_LIM'),
    '保护阈值有序（回差<限流<跳闸<INA240 量程）',
    'I_LIM_RELEASE=%.1f < I_LIM_SOFT=%.1f < OC_TRIP_A=%.1f < %.2fA；U_LIM_BACK=%.3f < U_LIM=%.3f'
    % (val('I_LIM_RELEASE'), val('I_LIM_SOFT'), val('OC_TRIP_A'), ina_pos_min,
       val('U_LIM_BACK'), val('U_LIM')))

# ---------------- 18. 软启动时间与控制周期 ----------------
chk('A18', val('SOFT_START_MS') > 0 and val('SOFT_START_MS') < 2000,
    '软启动时间合理', '%d ms' % val('SOFT_START_MS'))

# ---------------- 19. 控制周期 ----------------
ts = val('N_AVG') / val('F_SW')
chk('A19', near(ts, 47.06e-6, 0.5e-6), '控制周期 = 16/340k',
    '%.2f us -> %.2f kHz' % (ts * 1e6, 1 / ts / 1000))

# ---------------- 20. （已删除）过流饱和计数 ----------------
# 2026-11-12：ADC 码值饱和旁路已去掉，过流判据只剩"电流 ≥ OC_TRIP_A 持续 OC_TRIP_TICKS 拍"。
# 由 A5 保证 OC_TRIP_A 落在 INA240 的保证量程内，削顶后读数必然越限，不会漏跳。


# ---------------- 21. .ioc 与生成代码一致性 ----------------
def read(p):
    return io.open(p, encoding='utf-8').read()


def find(pat, txt):
    m = re.search(pat, txt)
    return m.group(1) if m else None


ioc_txt = read('SuperCapV3.ioc')
i2c_src = read('Core/Src/i2c.c')
hrt_src = read('Core/Src/hrtim.c')

t_ioc = find(r'I2C1\.Timing=(0x[0-9A-Fa-f]+)', ioc_txt)
t_src = find(r'hi2c1\.Init\.Timing\s*=\s*(0x[0-9A-Fa-f]+)', i2c_src)
chk('A21', t_ioc is not None and t_ioc.lower() == (t_src or '').lower(),
    'I2C1 时序：.ioc 与 i2c.c 一致', '.ioc=%s  i2c.c=%s' % (t_ioc, t_src))

# 解析 TIMINGR 并换算实际 SCL 频率（I2C1 内核时钟 = PCLK1 = 170 MHz）
if t_ioc:
    v = int(t_ioc, 16)
    presc = (v >> 28) & 0xF
    scldel = (v >> 20) & 0xF
    sdadel = (v >> 16) & 0xF
    sclh = (v >> 8) & 0xFF
    scll = v & 0xFF
    t_presc = (presc + 1) / 170e6
    t_low = (scll + 1) * t_presc
    t_high = (sclh + 1) * t_presc
    f_scl = 1.0 / (t_low + t_high)
    ok_f = 0.20e6 < f_scl <= 0.401e6
    ok_low = t_low >= 1.30e-6
    ok_setup = (scldel + 1) * t_presc >= 100e-9
    chk('A22', ok_f and ok_low and ok_setup, 'I2C 400kHz 快速模式时序合规',
        'f_SCL=%.0f kHz, t_LOW=%.3f us(>=1.3), t_SU;DAT=%.0f ns(>=100), '
        'PRESC=%d SCLDEL=%d SDADEL=%d SCLH=%d SCLL=%d'
        % (f_scl / 1e3, t_low * 1e6, (scldel + 1) * t_presc * 1e9,
           presc, scldel, sdadel, sclh, scll))

dt_ioc = set(re.findall(r'HRTIM1\.(?:Rising|Falling)Value-Output_T[AB]1T[AB]2=(\d+)', ioc_txt))
dt_rise = find(r'pDeadTimeCfg\.RisingValue\s*=\s*(\d+);', hrt_src)
dt_fall = find(r'pDeadTimeCfg\.FallingValue\s*=\s*(\d+);', hrt_src)
dt_ps_ioc = set(re.findall(
    r'HRTIM1\.PrescalerDead-Output_T[AB]1T[AB]2=HRTIM_TIMDEADTIME_PRESCALERRATIO_(\w+)', ioc_txt))
dt_ps_src = find(r'pDeadTimeCfg\.Prescaler\s*=\s*HRTIM_TIMDEADTIME_PRESCALERRATIO_(\w+);', hrt_src)
chk('A23', dt_ioc == {'10'} and dt_rise == '10' and dt_fall == '10'
          and dt_ps_ioc == {'MUL4'} and dt_ps_src == 'MUL4',
    'HRTIM 死区 10 计数 x MUL4(1.472ns)=14.7ns，.ioc/代码一致',
    '.ioc 计数=%s 预分频=%s | hrtim.c Rise=%s Fall=%s 预分频=%s'
    % (sorted(dt_ioc), sorted(dt_ps_ioc), dt_rise, dt_fall, dt_ps_src))

# ---------------- 24. HRTIM DLL 校准只能是单次 ----------------
# CubeMX 默认生成 HRTIM_CALIBRATIONRATE_3 = 2048 x tHRTIM ≈ 12 us（83 kHz）周期校准，
# 等于整机一直在重校准：每次校准扰动高分辨率边沿 -> 占空比抖动 -> 电感电流周期性脉动。
# 这个选项在 .ioc 里没有对应项，只能靠本检查防止重新生成代码时被悄悄改回去。
cal_rate = find(r'HAL_HRTIM_DLLCalibrationStart\(\s*&hhrtim1\s*,\s*(\w+)\s*\)', hrt_src)
chk('A24', cal_rate == 'HRTIM_SINGLE_CALIBRATION',
    'HRTIM DLL 只在上电校准一次（周期校准会抖动占空比）',
    'hrtim.c 传入 = %s' % cal_rate)


# ---------------- 25. 调试上报带宽 ----------------
usart_c  = read('Core/Src/usart.c')

n_ch = int(val('DEBUG_JF_MAX_CH') or 0)     # 宏已统一到 parameter.h
baud = int(find(r'huart2\.Init\.BaudRate\s*=\s*(\d+);', usart_c) or 0)
per  = val('CFG_DEBUG_PERIOD_MS')
fps  = (1000.0 / per) if per else 0.0
fb   = n_ch * 4 + 4
need = fb * fps
cap  = baud / 10.0
chk('A25', cap > 0 and 0 < need < 0.9 * cap, '调试上报带宽够用',
    '%.0f Hz x %d B = %.1f kB/s ；链路 %d baud = %.1f kB/s（占 %.0f%%）'
    % (fps, fb, need / 1e3, baud, cap / 1e3, (need / cap * 100.0) if cap else 0.0))

# ---------------- 26. （已删除）ADC 饱和旁路顺序 ----------------
# 2026-11-12：饱和旁路整条删除，A26 随之作废。

# ---------------- 输出 ----------------
print('=' * 96)
print('App/parameter.h 参数静态审计')
print('=' * 96)
print('%-5s %-5s %-38s %s' % ('编号', '结果', '检查项', '数值'))
print('-' * 96)
for no, st, title, detail in rows:
    print('%-5s %-5s %-38s %s' % (no, st, title, detail))
print('-' * 96)
print('共 %d 项，通过 %d，失败 %d' % (len(rows), len(rows) - len(fails), len(fails)))
if fails:
    print('\n失败项：')
    for no, title, detail in fails:
        print('  %s  %s  (%s)' % (no, title, detail))
print()

sys.stdout.close()
sys.stdout = OUT
print('done -> Tools/param_audit.txt  (%d/%d passed)' % (len(rows) - len(fails), len(rows)))
