/**
  ******************************************************************************
  * @file    comm_can.h
  * @brief   FDCAN2：0x30 控制帧接收 / 0x31 反馈帧发送（协议与旧固件逐字节一致）
  ******************************************************************************
  */
#ifndef __COMM_CAN_H
#define __COMM_CAN_H

#include "main.h"
#include "parameter.h"

typedef __PACKED_STRUCT
{
    uint8_t  State;              /* 超电开关状态 0/1 */
    uint16_t SuperCap_V_x100;    /* 电容电压 x100 */
    uint16_t Referee_P_x10;      /* 电管功率 x10（负值截 0） */
    uint16_t Chassis_P_x10;      /* 底盘功率 x10（负值截 0） */
    uint8_t  Status;             /* bit0-2 Ctrl.State；bit3 LCK / bit4 CAL / bit5 OC
                                    / bit6 OV|HV / bit7 其它（离线|节拍|通信|传感器） */
} Comm_Feedback_StructTypedef;   /* 8 字节，DLC = 8（实际按字节组装，本结构仅作文档） */

void Comm_Can_Init(void);
void Comm_Can_Send_Feedback(void);
void Comm_Can_Monitor(void);      /* 100 Hz 任务里调用：三类总线异常自动 Stop+Start */
uint8_t Comm_Can_Is_Online(void); /* 1 = 总线正常（能收发） */

/* 诊断计数（调试器直接读）：自愈次数 / 入队失败 / 被挡掉的发送 */
extern volatile uint16_t Can_RecoverCnt, Can_TxFail, Can_TxSkip;

#endif /* __COMM_CAN_H */
