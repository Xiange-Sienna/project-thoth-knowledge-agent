"""D号: 插入/清空/检查测试数据。用法见底部 __main__。"""

import os
import sys

from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

supabase = create_client(os.environ["SUPABASE_URL"], os.environ["SUPABASE_KEY"])


def seed() -> None:
    print("插入测试数据...")

    smes = (
        supabase.table("smes")
        .insert(
            [
                {
                    "name": "张三",
                    "specialization": "IT支持",
                    "sub_areas": ["网络连接", "设备管理", "账户权限"],
                    "contact_email": "zhangsan@company.com",
                },
                {
                    "name": "李四",
                    "specialization": "员工福利",
                    "sub_areas": ["年假政策", "医疗保险", "薪资发放"],
                    "contact_email": "lisi@company.com",
                },
                {
                    "name": "王五",
                    "specialization": "法务合规",
                    "sub_areas": ["合同审核", "知识产权", "保密协议"],
                    "contact_email": "wangwu@company.com",
                },
            ]
        )
        .execute()
    )

    sme_it_id = smes.data[0]["sme_id"]
    sme_hr_id = smes.data[1]["sme_id"]
    sme_law_id = smes.data[2]["sme_id"]

    supabase.table("knowledge_entries").insert(
        [
            {
                "sme_id": sme_it_id,
                "topic": "IT设备管理",
                "status": "approved",
                "content": """\
## IT设备管理

**负责范围：** 负责公司所有IT设备申请、网络连接、账户权限问题。

**不负责范围 / 需要转交的情况：**
- 硬件维修（送外部维修商处理）
- 业务系统账号权限（联系各业务部门管理员）

**核心知识点：**
- 设备申请：入职首日提交IT申请表，审批时间1-2个工作日，加急需联系IT主管
- VPN连接：使用 GlobalProtect 客户端，服务器地址 vpn.company.com，端口443
- 密码重置：通过 IT Portal (portal.company.com) 自助重置，或发邮件至 helpdesk@company.com
- 软件安装：通过公司软件中心申请，不可自行安装未授权软件

**标准流程：**
1. 登录 IT Portal (portal.company.com)
2. 选择对应申请类型（设备/软件/权限）
3. 填写申请表单并提交
4. 等待IT主管审批（1-2个工作日）
5. 审批通过后到IT服务台领取或远程配置

**常见问题：**
- 问：电脑无法连接VPN怎么办？
  答：检查GlobalProtect是否启动，确认服务器地址为 vpn.company.com，若仍无法连接联系 helpdesk@company.com
- 问：忘记电脑开机密码怎么办？
  答：携带工牌到IT服务台，当天可完成重置

**注意事项 / 例外情况：**
- 加急申请（如入职当天必须使用设备）需联系IT主管直接审批，绕过常规1-2天流程

**信息缺口：**
- 暂无明显信息缺口""",
                "source_interviews": [],
            },
            {
                "sme_id": sme_hr_id,
                "topic": "员工福利政策",
                "status": "approved",
                "content": """\
## 员工福利政策

**负责范围：** 负责薪资、年假、医疗保险及入离职相关事务。

**不负责范围 / 需要转交的情况：**
- 绩效评定（联系直属领导或HR业务伙伴）
- 培训报名（联系培训中心）

**核心知识点：**
- 年假：入职第一年10天，第二年起每年增加1天，上限20天，年底未用完可保留5天至次年3月
- 医疗保险：入职30天后生效，覆盖员工本人及直系家属
- 薪资发放：每月15日发放上月工资，遇节假日提前至最近工作日
- 年终奖：每年1月发放，根据个人绩效和公司业绩综合评定

**标准流程（年假申请）：**
1. 登录HR系统，选择"假期申请"
2. 填写假期类型、日期，提前至少3天提交
3. 直属领导审批后生效
4. 审批结果通过系统邮件通知

**常见问题：**
- 问：如何申请年假？
  答：在HR系统提交申请，提前3天，直属领导审批后生效
- 问：离职需要提前多久通知？
  答：试用期提前3天，正式员工提前30天，书面提交

**注意事项 / 例外情况：**
- 年末未使用年假超出5天部分将自动作废，不可累计至次年

**信息缺口：**
- 暂无明显信息缺口""",
                "source_interviews": [],
            },
            {
                "sme_id": sme_law_id,
                "topic": "合同审核流程",
                "status": "approved",
                "content": """\
## 合同审核流程

**负责范围：** 负责公司对外合同的法律审核、保密协议及知识产权相关咨询。

**不负责范围 / 需要转交的情况：**
- 合同商务条款谈判（联系采购或销售部门）
- 劳动合同（联系HR）

**核心知识点：**
- 合同金额超过5万元需法务部审核，10万元以上需法务总监签字
- 标准NDA（保密协议）审核周期为2-3个工作日
- 优先使用公司模板库中的标准合同模板，可缩短审核时间
- 涉及知识产权转让的合同必须经法务部审核，不可自行签署

**标准流程（合同审核）：**
1. 确认是否有公司标准模板，优先使用模板
2. 通过OA系统提交合同审核申请，附上合同文本
3. 法务部分配审核人员（2-5个工作日）
4. 审核意见通过OA系统反馈，如有修改意见按要求修改后重新提交
5. 审核通过后，按合同金额走相应签字授权流程

**常见问题：**
- 问：合同审核需要多长时间？
  答：标准合同3-5个工作日，NDA为2-3个工作日，加急情况可联系法务部主管协商
- 问：可以用对方提供的合同模板吗？
  答：可以，但必须提交法务审核，审核周期可能比使用公司模板更长

**注意事项 / 例外情况：**
- 紧急合同（如项目启动在即）可申请加急审核，需提供加急原因说明

**信息缺口：**
- 暂无明显信息缺口""",
                "source_interviews": [],
            },
        ]
    ).execute()

    print("✅ 测试数据插入完成")
    print(f"   IT支持 SME:   {sme_it_id}")
    print(f"   员工福利 SME: {sme_hr_id}")
    print(f"   法务合规 SME: {sme_law_id}")
    print()
    print("注意：embedding 字段为空，pgvector 语义检索需要先调用 /synthesize 生成向量，")
    print("或在 Supabase 中手动运行更新脚本。")
    print("Demo 建议：用 SME Portal 做一轮真实访谈+合成，这样才有 embedding 可以检索。")


def clear() -> None:
    print("清空数据...")
    tables = [
        "query_logs",
        "query_sessions",
        "knowledge_entries",
        "interview_turns",
        "interviews",
        "smes",
    ]
    for t in tables:
        supabase.table(t).delete().neq("created_at", "1900-01-01").execute()
    print("✅ 数据已清空")


def check() -> None:
    smes = supabase.table("smes").select("sme_id,name,specialization").execute()
    entries = (
        supabase.table("knowledge_entries")
        .select("entry_id,topic,status")
        .execute()
    )
    print(f"SME 档案：{len(smes.data)} 条")
    for s in smes.data:
        print(f"  {s['sme_id']}  {s['name']} / {s['specialization']}")
    print(f"知识条目：{len(entries.data)} 条")
    for e in entries.data:
        print(f"  {e['entry_id']}  {e['topic']} / {e['status']}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "seed"
    if cmd == "clear":
        clear()
    elif cmd == "check":
        check()
    else:
        seed()
