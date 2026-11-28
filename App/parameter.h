/**
  ******************************************************************************
  * @file    parameter.h
  * @brief   ★ 全部可调参数的唯一来源 —— 调参只改这个文件 ★
  *
  *  不在这里、也不要手改的硬件锁定项：
  *    HRTIM 周期/比较值下限（modulator.c，与 .ioc 的预分频/周期绑定）、
  *    中断优先级（app_main.c + .ioc 的 NVIC 段）、Core/ 下的 CubeMX 生成代码。
  *
  *  改完跑：python Tools/check_params.py   静态约束 + .ioc 一致性
  *          python Tools/sim_ctrl.py        环参数/阶跃仿真
  ******************************************************************************
  */
#ifndef __PARAMETER_H
#define __PARAMETER_H

/* ==================== ★ 电容组耐压（换电容组只改这一行）====================
   填电容组允许的**最高电压**（物理极限）。下面所有充电/泄放/保护阈值都由它
   按固定伏数裕量推出来，所以换 6 串 / 7 串 / 8 串电容组时只改这里：
       6 串 4.25 V/串  -> 25.5 ~ 26.5
       7 串 4.20 V/串  -> 29.4
       8 串 4.20 V/串  -> 33.6
   注意：
     1) 改大后 V_A(24 V) 可能低于电容电压，调制器会长期工作在 boost 区，
        要复核 D_B 范围和实际散热；
     2) 能量上限 E_TGT/E_MAX 只跟电容容量有关，不随耐压自动变，换组要一起改。 */
#define CAP_V_MAX        26.5f

/* ======================== 硬件 ======================== */
#define L_IND            10e-6f         /* L2 XAL1510-103MED 10 µH */
#define R_DS_ON          6.6e-3f        /* BSC066N06NS @10V,25C（热 8.9 mΩ） */
#define DCR_IND          5.0e-3f        /* XAL1510 典型 DCR */
#define R_BRIDGE         (2.0f*R_DS_ON + DCR_IND)   /* 桥内串联 18.2 mΩ（BOM 推算） */
#define R_SHUNT          4e-3f          /* R6/R77/R79；换 2 mΩ 时必须同步改 I_SENS_GAIN */
#define C_BUS            500e-6f        /* C26 470u + 3x10u */
#define V_NOM            24.0f
#define F_SW             340000.0f

#define R_LEFF_MEAS      68.8e-3f       /* 实测等效串联电阻，是 BOM 的 3.8 倍（只用于建模/散热估算） */
#define DT_DUTY_MEAS     0.0056f        /* 实测占空比误差（死区量级） */

/* ======================== 采样 ======================== */
#define N_AVG            16             /* ADC 块平均点数 -> 47.06 µs / 21.25 kHz */
#define TS_CTRL          ((float)N_AVG / F_SW)
#define ADC_V_GAIN       11.0f          /* (100k+10k)/10k 分压 */
#define ADC_VREF         3.3f
#define ADC_FULL         4096.0f
#define I_SENS_GAIN      12.5f          /* 1/(20×4mΩ) = 12.5 A/V；换 2 mΩ -> 25 */
#define I_SENS_ZERO      1.65f          /* REF3033/2 */

#define D_MIN_EST        0.25f          /* I_L 重构时 D 的下限，防小占空比放大噪声 */
#define SAMPLE_AVG_N     21u            /* 显示/上报块平均窗口 ≈1 ms */

#define CH_VA            0
#define CH_IA            1
#define CH_IREF          2
#define CH_IB            3
#define CH_VB            4
#define CH_NUM           5

/* ======================== 调制器 ======================== */
#define DMAX             0.92f          /* 低边导通 235 ns，自举才充得满（0.95 只有 147 ns） */
#define DMIN             0.05f
#define DMIN_ABS         0.012f         /* D_A 绝对下限：CMP4=CMP3/2 必须 ≥96 计数；V_B≈0 时不能用 DMIN 硬钳 */
#define MOD_DH           0.10f          /* 过渡区共同占空比下压量 */
#define MOD_RB           0.08f
#define MOD_BLEND        0.10f

/* ======================== 显示 ======================== */
#define UI_LP_HZ         10.0f          /* 屏上数值的一阶低通 */
#define KP_UI            (6.2831853f * UI_LP_HZ / 1000.0f)   /* 在 1 kHz 任务里算 */
#define UI_PBAR_MAX      120.0f         /* W：功率条满量程 */

/* ======================== 电流环 ======================== */
#define CUR_FC           750.0f         /* 实测最优；再快收益 <1%，噪声反而 +30% */
#define KP_CUR           (6.2831853f * CUR_FC * L_IND / V_NOM)
#define KI_CUR           (KP_CUR * 6.2831853f * (CUR_FC / 5.0f))
#define U_LIM            0.08f          /* u 限幅；@R_eff=68.8 mΩ 对应约 27.7 A 的电流上限 */
#define I_L_MAX          18.0f

/* ======================== 功率环 ======================== */
#define LPF_CHA_HZ       2000.0f
#define LPF_REF_HZ       150.0f         /* 误差通道带宽，别为了滤抖动调低（sim 实测会恶化 5~10 倍） */
#define TRIM_FC          5.0f
#define KI_PWR           (6.2831853f * TRIM_FC)
#define TRIM_MAX         15.0f          /* W：修正权限 */
#define KP_PWR           0.0f           /* 备用比例项，默认关 */
#define TRIM_SLEW_W_S    100.0f         /* Trim 积分速率上限，防卸载瞬间冲过头 */
#define P_REV_MAX        40.0f          /* W：允许倒灌电管的最大功率 */

/* ======================== 缓冲环 ======================== */
#define E_TGT            55.0f          /* J */
#define E_CRIT           10.0f          /* 低于此值只回充不取电 */
#define E_MIN            0.0f
#define E_MAX            60.0f
#define KP_E             1.0f           /* W/J -> τ=1 s */
#define P_OVER           5.0f           /* 允许超限额，换"取满" */
#define LPF_E_HZ         0.5f

/* ======================== 电容电压 / 电流 ======================== */
#define I_B_MAX          15.0f          /* A：RM 规则，充放对称 */

/* 以下阈值全部由 CAP_V_MAX 派生（见文件开头），裕量是固定伏数、不随耐压缩放 */
#define V_HW_MAX         (CAP_V_MAX)            /* 物理极限：只上报 FLT_HW_OV，PWM 保持以继续泄放 */
#define V_HW_CUTOFF      (CAP_V_MAX + 0.3f)     /* 最后防线：到这里才真正关 PWM */
#define V_OV_TRIP        (CAP_V_MAX - 0.5f)     /* 过压跳闸点 */
#define V_CHG_REGEN      (CAP_V_MAX - 0.6f)     /* 动能回收放宽点 */
#define V_OV_UNLOCK      (CAP_V_MAX - 1.0f)     /* 泄放到此电压自动解锁高压故障 */
#define V_CHG_MAX        (CAP_V_MAX - 1.0f)     /* 正常充电调节点 */

#define V_OV_HYST        0.2f
#define V_TAP_CHG        1.0f           /* 充电电流在此带宽内线性收窄 */
#define V_TAP_REGEN      0.4f
#define V_DIS_MIN        8.0f           /* 低于此值禁止放电，只做 I_PRE 预充 */
#define V_TAP_DIS        1.5f
#define I_DUMP           1.0f           /* 泄放电流 */
#define I_PRE            2.0f           /* 深放电恒流预充 */

/* ======================== 保护 ======================== */
#define SAFE_V_REF_MAX   32.0f          /* V_A 过压跳闸 */
#define SAFE_V_REF_CLR   31.0f
#define OV_DEB_MS        10             /* 过压防抖；不加会被上电毛刺打成 HardLock */
#define OV_FAST_TICKS    43u            /* 2 ms @21.25 kHz */
#define CHASSIS_OFF_V    18.0f
#define CHASSIS_ON_V     19.0f

#define CFG_OC_PROTECT   1              /* 1=过流跳闸（≥OC_TRIP_A 连续 4 拍 -> 锁存关 PWM） */
#define CFG_OC_LIMIT     1              /* 1=按 I_LIM_SOFT 压制（只压占空比、不跳闸）；0=完全不压 */

#define OC_TRIP_A        18.0f          /* A：过流动作点（INA240 保证量程 18.1 A，贴边；4 拍去抖） */
#define OC_TRIP_TICKS    4              /* 连续 4 拍（188 µs）才判 */

#define I_LIM_SOFT       (OC_TRIP_A-0.5f) /* A：电感电流上限，越限即压制（先于跳闸动作） */
#define I_LIM_RELEASE    (I_LIM_SOFT-1.0f)/* A：回差释放（1 A） */
#define U_LIM_BACK       0.02f          /* 限流时每拍强制回退的 u 步长 */

/* ======================== 时序 / 任务节拍 ======================== */
#define DIV_ENERGY       128u           /* 缓冲环 21.25k/128 = 166 Hz */
#define TASK_10MS_DIV    10u            /* 1 kHz 任务：10 拍 = 10 ms */
#define TASK_100MS_DIV   100u           /* 100 拍 = 10 Hz（灯语 / OLED） */
#define TICK_LOST_MS     5u             /* 连续这么久没有控制中断 -> 判节拍丢失 */
#define TICK_RECOVER_MS  20             /* 丢拍后每 20 ms 重开 ADC1 + 重写 CMP4 */
#define COMM_TIMEOUT_MS  500
#define SOFT_START_MS    300
#define FAULT_RETRY_WIN_MS 10000
#define FAULT_RETRY_MAX  3              /* 窗口内 3 次硬跳闸 -> FLT_LOCK，只能断电 */
#define FAULT_COOL_MS    200            /* 故障消失后静默这么久再重试，防跳闸-重启循环 */

/* ======================== 模式开关 ======================== */
#define CFG_RESET_ON_COMM_LOSS  0
#define CFG_IWDG_ENABLE         1
#define CFG_DEBUG_UART          0       /* 上车改 0 */
#define CFG_DEBUG_PERIOD_MS     1       /* 1 = 1 kHz；每帧 60 B，链路 100 kB/s 够用 */
#define DEBUG_JF_MAX_CH         14u     /* JustFloat 通道数（缓冲按此分配） */
#define CFG_CALIB_REQUIRED      1       /* 1 = 芯片 UID 不在 calib.c 标定表里就不许使能
                                           （红灯常亮 + OLED 显示 "S1 CAL"）；
                                           0 = 只报警不拦，用默认系数照常跑 */

/* ======================== 诊断模式 ======================== */
#define CFG_CUR_STEP_TEST   0           /* 1 = 功率环旁路，I_L_Ref 换成方波（仅台架） */
#define CUR_STEP_BIAS       2.0f
#define CUR_STEP_AMP        1.0f
#define CUR_STEP_HALF_MS    25
#define CFG_DT_COMP         0           /* 1 = 死区补偿（需 A/B 验证；符号反了就取负） */
#define DT_COMP             0.0056f
#define DT_COMP_LIN         1.75f

/* ======================== OLED / I2C ======================== */
#define OLED_I2C_ADDR    0x78           /* 7bit 0x3C << 1 */
#define OLED_PAGE_NUM    8u
#define I2C_TIMEOUT_MS   2u             /* 基础超时；实际按字节数追加（i2c_guard.c） */
#define I2C_BYTE_US      40u
#define I2C_FAIL_MAX     3u             /* 连续失败 3 次判离线 */
#define OLED_PROBE_MS    2000u          /* 离线后每 2 s 探一次 */

/* ======================== 协议 / 通信 ======================== */
#define CAP_CAN_RX_ID    0x30
#define CAP_CAN_TX_ID    0x31
#define CAN_TRIP_MS      100u           /* 总线异常持续 100 ms -> Stop+Start 自愈 */
#define CAN_RETRY_MS     200u           /* 两次自愈的最小间隔 */
#define CAN_STALL_MS     1000u          /* 这么久没成功发出过帧 -> 判异常并重启 */
#define TX_LINE_MAX      96u

/* ======================== 工具宏 ======================== */
#define CLAMP(x, lo, hi)  (((x) < (lo)) ? (lo) : (((x) > (hi)) ? (hi) : (x)))

#endif /* __PARAMETER_H */
