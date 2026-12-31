"""SEO/GEO hooks：为每个页面注入 Open Graph / Twitter Card 元标签与 JSON-LD 结构化数据。

v4（2026-11-16，GEO 强化第二轮）：
  - OG / Twitter Card（v1 沿用）
  - JSON-LD：全站 WebSite（新增站内搜索 SearchAction）+ 文章页 TechArticle（v2 沿用）
  - v3 沿用：每篇独立 description/keywords、FAQPage、BreadcrumbList、dateModified/about
  - 新增 v4：
    1) 文章页 TechArticle 补 proficiencyLevel / wordCount / timeRequired / articleSection /
       teaches / mentions（自动从正文内链解析，形成站内知识图谱）
    2) 栏目页注入 CollectionPage + ItemList（全站文章清单，AI 引擎一次抓全目录）
    3) 构建后自动生成 llms.txt（站点级 AI 摘要，配 docs/robots.txt 明确允许 AI 爬虫）

v4.1（2026-11-23）：摘要规范升级——description 与开头导读块只写本文相关内容，
  去掉栏目期数 / 版本对比 / 交付目录 / 分镜 / 订阅更新频率等非本文信息；
  CollectionPage 与 llms.txt 的篇数一律由扫描结果动态生成，不再写死。

v4.2（2026-11-30）：摘要规范 v2——全站免费版（含开头导读块）清理栏目定位语 /
  系列主线编号 / 类型自述 / 埋钩子预告等本文以外文字；分镜脚本等交付元信息
  在免费版全文零容忍；标题/日期/关键词映射补 19/20/21。

v4.3（2026-12-07）：标题/日期/关键词映射补 22/23/24（M6 控制与规划起步）。

v5（2026-12-08）：多栏目注册表——从单栏目硬编码改为 SECTIONS 字典驱动，
  新增 Maker_Tutorial（从零造机器人·创客教程）栏目；文章页/栏目页/llms.txt
  全部按栏目名动态取 name / url_suffix / 标题 / 日期 / 关键词，两个栏目互不干扰；
  互链 mentions 支持跨栏目（理论↔实战），llms.txt 分栏目输出目录。
"""
import json
import re
from pathlib import Path

# ============================================================
# 机器人炼金术（理论栏目）
# ============================================================
PUBLISH_DATES = {
    "01-se3-pose-representation": "2026-10-23",
    "02-humanoid-2026-state": "2026-10-23",
    "03-why-robots-cannot-fold-clothes": "2026-10-23",
    "04-jacobian-velocity-translator": "2026-10-26",
    "05-robot-brain-race-vla": "2026-10-26",
    "06-dexterous-hand-why-hard": "2026-10-26",
    "07-forward-kinematics-dh-poe": "2026-11-02",
    "08-inverse-kinematics-dls": "2026-11-02",
    "09-rl-humanoid-sim2real": "2026-11-02",
    "10-rigid-body-dynamics-rnea": "2026-11-09",
    "11-world-model-for-robots": "2026-11-09",
    "12-why-robots-fall-when-pushed": "2026-11-09",
    "13-contact-mechanics-friction-cone": "2026-11-16",
    "14-cost-of-reproducing-a-paper": "2026-11-16",
    "15-why-robots-drift-without-vision": "2026-11-16",
    "16-kalman-filter-geometry": "2026-11-23",
    "17-what-deployment-really-means": "2026-11-23",
    "18-why-roomba-knows-where-it-is": "2026-11-23",
    "19-factor-graph-and-sliding-window": "2026-11-30",
    "20-data-flywheel-math": "2026-11-30",
    "21-why-robots-must-forget": "2026-11-30",
    "22-wbc-constraint-stacking": "2026-12-07",
    "23-vla-action-tokens-latency": "2026-12-07",
    "24-hand-eye-calibration-error": "2026-12-07",
}

DEFAULT_KEYWORDS = (
    "机器人学,机器人炼金术,SE(3),运动学,动力学,RNEA,雅可比,逆运动学,"
    "正运动学,接触力学,摩擦锥,互补条件,LCP,状态估计,IMU漂移,论文复现,"
    "人形机器人,具身智能,世界模型,VLA,sim2real,平衡控制,"
    "卡尔曼滤波,EKF,误差状态卡尔曼滤波,ESKF,因子图,滑窗优化,里程计,定位,部署判据,可靠性,"
    "Schur补,边缘化,FEJ,回环检测,位姿图,稀疏矩阵,高斯牛顿,GTSAM,"
    "数据飞轮,学习曲线,边际收益递减,数据多样性,缩放定律,采集成本,预算分配,"
    "全身控制,WBC,加权最小二乘,任务优先级,关节限幅,主动集,二次规划,实时控制,算力预算,"
    "动作token,action chunk,推理延迟,算力占用,自回归解码,陈旧动作,抓取成功率,"
    "手眼标定,AX=XB,eye-in-hand,四元数,SVD,最小二乘,误差传播,可辨识性,抓取精度"
)

ARTICLE_TITLES = {
    "01-se3-pose-representation": "机器人的「位置」到底是什么：从旋转矩阵到 SE(3)",
    "02-humanoid-2026-state": "2026 年的人形机器人：从「演示视频」到「工时账单」",
    "03-why-robots-cannot-fold-clothes": "为什么机器人还不会帮你叠衣服",
    "04-jacobian-velocity-translator": "雅可比：机器人每秒都在做的「单位换算」",
    "05-robot-brain-race-vla": "2026 机器人大脑之战：VLA 三条路线",
    "06-dexterous-hand-why-hard": "灵巧手为什么这么难",
    "07-forward-kinematics-dh-poe": "正运动学：从 DH 参数到乘积指数（PoE）公式",
    "08-inverse-kinematics-dls": "逆运动学：数值迭代、阻尼最小二乘与冗余自由度",
    "09-rl-humanoid-sim2real": "强化学习做人形运动控制：从仿真到真机的 gap 清单",
    "10-rigid-body-dynamics-rnea": "刚体动力学：牛顿-欧拉递推（RNEA）到底在递推什么",
    "11-world-model-for-robots": "世界模型进机器人：预测未来，还是换个说法做规划",
    "12-why-robots-fall-when-pushed": "为什么机器人被推一下就倒，而你不会",
    "13-contact-mechanics-friction-cone": "接触力学入门：摩擦锥、互补条件，以及腿式机器人为什么会抖",
    "14-cost-of-reproducing-a-paper": "复现一篇机器人论文，真实成本是多少",
    "15-why-robots-drift-without-vision": "机器人为什么闭着眼走两步就歪：从 IMU 漂移说起",
    "16-kalman-filter-geometry": "卡尔曼滤波的几何解释：它不是公式，是高斯分布的搬运",
    "17-what-deployment-really-means": "人形机器人「部署」到底看什么：从演示视频到工时账单",
    "18-why-roomba-knows-where-it-is": "你家的扫地机器人，可能比人形机器人更懂「我在哪」",
    "19-factor-graph-and-sliding-window": "因子图与滑窗优化：VIO/SLAM 为什么最终都收敛到这张图",
    "20-data-flywheel-math": "数据飞轮的数学：为什么「再采 10 倍数据」有时只是浪费",
    "21-why-robots-must-forget": "机器人为什么必须「边走边忘」：记得越全，反而越容易走丢",
    "22-wbc-constraint-stacking": "全身控制 WBC：十几个任务和一个方程，怎么在 1 毫秒里算出折中动作",
    "23-vla-action-tokens-latency": "VLA 一次吐多少步动作：一张算力与陈旧的延迟账单",
    "24-hand-eye-calibration-error": "看得见却抓不准：手眼标定里那 0.7°，怎么变成 5 毫米",
}

# ============================================================
# 从零造机器人·创客教程（实战栏目，v5 新增）
# ============================================================
MAKER_PUBLISH_DATES = {
    "01-getting-started": "2026-12-08",
    "02-circuit-basics": "2026-12-08",
    "03-hello-actuator": "2026-12-08",
    "04-chassis-mechanics": "2026-12-08",
    "05-motion-control": "2026-12-08",
    "06-remote-control": "2026-12-08",
    "07-obstacle-avoidance": "2026-12-08",
    "08-pid-line-following": "2026-12-08",
    "09-imu-attitude": "2026-12-08",
    "10-camera-vision": "2026-12-08",
    "11-slam-localization": "2026-12-08",
    "12-modular-interface": "2026-12-08",
    "13-robot-arm-design": "2026-12-08",
    "14-servo-teach": "2026-12-08",
    "15-gripper-design": "2026-12-08",
    "16-character-design": "2026-12-08",
    "17-head-gimbal": "2026-12-10",
    "18-wheel-leg-base": "2026-12-10",
    "19-torso-skeleton": "2026-12-10",
    "20-skin-shell": "2026-12-12",
    "21-eye-hand-calibration": "2026-12-12",
    "22-autonomous-grasp": "2026-12-12",
    "23-smart-grasp": "2026-12-12",
    "24-wakeup": "2026-12-12",
    "25-voice-command": "2026-12-12",
    "26-smart-home": "2026-12-12",
    "27-mqtt-home-assistant": "2026-12-12",
    "28-tts-dialogue": "2026-12-12",
    "29-network-base": "2026-12-12",
    "30-llm-qa": "2026-12-12",
    "31-xiaozhi-assistant": "2026-12-12",
    "32-cloud-remote": "2026-12-12",
    "33-multimodal-butler": "2026-12-12",
    "34-espnow-direct": "2026-12-12",
    "35-lora-formation": "2026-12-13",
    "36-hybrid-network": "2026-12-13",
    "37-dual-robot-carry": "2026-12-13",
    "38-force-coordination": "2026-12-13",
    "39-task-allocation": "2026-12-13",
    "40-distributed-mapping": "2026-12-13",
    "41-formation-control": "2026-12-13",
    "42-cooperative-obstacle-avoidance": "2026-12-13",
    "43-encirclement": "2026-12-13",
    "44-relay-transport": "2026-12-14",
    "45-swarm-retrospective": "2026-12-14",
    "46-compute-platform": "2026-12-14",
    "47-quantization-deploy": "2026-12-14",
    "48-tool-calling": "2026-12-14",
    "49-vlm-intro": "2026-12-14",
    "50-vln": "2026-12-14",
    "51-open-vocab-detection": "2026-12-21",
    "52-task-planning": "2026-12-22",
    "53-replanning": "2026-12-22",
    "54-memory-rag": "2026-12-22",
    "55-continual-learning": "2026-12-22",
    "56-safety-alignment": "2026-12-23",
    "57-embodied-review": "2026-12-23",
    "58-decision-routing": "2026-12-21",
    "59-rag-knowledge": "2026-12-14",
    "60-memory-system": "2026-12-15",
    "61-proactive-reminder": "2026-12-15",
    "62-anomaly-detection": "2026-12-15",
    "63-battery-rescue": "2026-12-16",
    "64-ota-upgrade": "2026-12-16",
    "65-emotion-model": "2026-12-23",
    "66-emotion-expression": "2026-12-24",
    "67-tone-recognition": "2026-12-24",
    "68-user-profile": "2026-12-24",
    "69-dialogue-memory": "2026-12-28",
    "70-relationship": "2026-12-29",
    "71-touch-sensing": "2026-12-30",
    "72-proactive-interaction": "2026-12-31",
    "73-biorhythm": "2027-01-01",
    "74-gamification": "2027-01-02",
    "75-pet-behavior": "2027-01-03",
    "76-companion-review": "2027-01-04",
    "77-biped-basics": "2027-01-05",
    "78-leg-servo": "2027-01-06",
    "79-static-gait": "2027-01-07",
    "80-multi-leg-gait": "2027-01-08",
    "81-terrain-adapt": "2027-01-09",
    "82-fall-recovery": "2027-01-10",
    "83-rotor-basics": "2027-01-11",
    "84-air-ground": "2027-01-12",
    "85-soft-gripper": "2027-01-13",
    "86-soft-torso": "2027-01-14",
    "87-dynamics-sim": "2027-01-15",
    "88-form-factor-guide": "2027-01-16",
    "89-ros2-advanced": "2027-01-17",
    "90-nav2-stack": "2027-01-18",
    "91-arm-kinematics": "2027-01-19",
    "92-arm-dynamics": "2027-01-20",
    "93-arm-force-control": "2027-01-21",
    "94-object-detection": "2027-01-22",
    "95-semantic-segmentation": "2027-01-23",
    "96-visual-slam": "2027-01-24",
    "97-deep-rl": "2027-01-25",
    "98-imitation-learning": "2027-01-26",
    "99-vlm": "2027-01-27",
    "100-multimodal-agent": "2027-01-28",
}

MAKER_DEFAULT_KEYWORDS = (
    "从零造机器人,创客教程,ESP32,Arduino,呼吸灯,PWM,LEDC,占空比,gamma校正,"
    "查表法LUT,面包板,物料清单,BOM,最小可动系统,闪烁融合,3D打印,舵机,电机,"
    "TB6612,循迹,避障,PID,IMU,视觉识别,SLAM,机械臂,爪子,眼手标定,"
    "运动控制,逆运动学,画圆,里程计,串口指令,遥控,虚拟摇杆,WebSocket,蓝牙,通信延迟,"
    "超声波,HC-SR04,红外测距,中值滤波,状态机,脱困,声速,"
    "比例积分微分,Kp,Ki,Kd,稳态误差,过冲,积分限幅,抗饱和,整定,"
    "MPU6050,倾角,加速度计,陀螺仪,零偏,互补滤波,漂移,四元数,"
    "摄像头,颜色识别,HSV,色相,饱和度,连通域,质心,追球,光照鲁棒,OpenMV,"
    "粒子滤波,栅格地图,占据栅格,log-odds,回环检测,激光雷达,深度相机,micro-ROS,"
    "模块化,接口设计,标准化,孔位,网格,M3,扩展槽位,堆叠,重心,可插拔,"
    "自由度,关节扭矩,舵机选型,防倾覆,工作空间,大臂,小臂,装配,"
    "PCA9685,示教编程,正运动学,关节角,插值,回放,脉宽,I2C,动作JSON,"
    "夹爪,三爪,自定心,夹持力,摩擦力,防滑垫,硅胶垫,包络,抓取姿态,力控,"
    "角色设计,人设,三视图,配色,高宽比,体型,稳定性,规格书,参数化,Fusion360,"
    "语音唤醒,TTS,MQTT,Home Assistant,大模型问答,端侧AI,群体智能,双足ZMP,"
    "产品化,PCB,OTA,故障排除"
)

MAKER_ARTICLE_TITLES = {
    "01-getting-started": "开工准备：工具、物料与最小可动系统，用一块 ESP32 打通第一条指令链路",
    "02-circuit-basics": "电路基本功：电源、面包板与万用表，让电路不出事的四条铁律",
    "03-hello-actuator": "Hello Actuator：电机与舵机点兵，让机器人动起来的两种执行器",
    "04-chassis-mechanics": "机械结构：从图纸到能跑的底盘，差速三轮的三个公式",
    "05-motion-control": "运动控制：前进转弯画圆，把指令翻译成左右轮速",
    "06-remote-control": "远程操控：手机网页手柄与蓝牙，手指坐标怎么变成小车动作",
    "07-obstacle-avoidance": "避障：超声波加红外不撞墙，中值滤波与状态机的第一堂感知课",
    "08-pid-line-following": "循迹与测速：PID 入门，Kp/Ki/Kd 三个参数各自管什么",
    "09-imu-attitude": "姿态感知：IMU 与不翻车，加速度计陀螺仪互补滤波取长补短",
    "10-camera-vision": "看得见：摄像头与图像识别，用 HSV 颜色阈值追球",
    "11-slam-localization": "建图与定位：SLAM 入门，粒子滤波与回环检测怎么让机器人认路",
    "12-modular-interface": "你的机器人，无限扩展：模块化接口打底（20mm 孔距与 6pin 接口）加机械臂/语音/大模型/多机协同/开源发布五种扩展方向",
    "13-robot-arm-design": "机械臂机械设计与装配：自由度、关节扭矩与防倾覆三道算术题",
    "14-servo-teach": "舵机驱动与示教编程：PCA9685 分辨率、正运动学与示教插值三步让机械臂听话地动",
    "15-gripper-design": "爪子工程：夹爪设计与抓得稳，夹持力、三爪包络与摩擦防滑三笔账",
    "16-character-design": "角色设计：先画人设再动螺丝刀，功能反推外形、三视图比例与体型稳定性",
    "17-head-gimbal": "头部：让视觉模块长在脖子上，二自由度云台把视场撑到240°、重心配重与表情电流四笔账",
    "18-wheel-leg-base": "轮足底座：底盘伪装成腿，轮径越障、升降腿重心、悬挂预压与轮足模式切换",
    "19-torso-skeleton": "躯干与骨架：把头手脚身装成整体，铝型材主梁、分层布局与走线散热接地",
    "20-skin-shell": "皮肤与外壳：3D打印外观件与涂装，分片降翘边、磁吸快拆、涂装耐磨与NFC换装",
    "21-eye-hand-calibration": "眼手标定：让相机告诉手臂东西在哪，针孔模型、棋盘格四点法、眼在手与眼在外、镜头畸变校正",
    "22-autonomous-grasp": "自主抓取：看见→定位→抓起来，抓取流水线、姿态规划、碰撞检测与失败重试把成功率拉到98.4%",
    "23-smart-grasp": "升级之路：从能抓到聪明地抓，动态预测、堆叠逐层、未知物体GPD评分与力控防震荡",
    "24-wakeup": "会听：麦克风阵列与离线唤醒，INMP441数字麦、I2S三线、ESP-SR离线唤醒与双麦波束成形",
    "25-voice-command": "听得懂：语音识别与指令解析，三路线选型、动词+对象+参数指令表、方言与指令冲突应对",
    "26-smart-home": "会控家电：红外学码发码+继电器控220V，38kHz NEC协议、光耦隔离与打火寿命，说开灯真的开灯",
    "27-mqtt-home-assistant": "接入全屋智能：MQTT+Home Assistant，Broker发布订阅、分层Topic双向同步、传感器上报与断线重连",
    "28-tts-dialogue": "会说：语音合成与多模态交互闭环，离线DFPlayer与在线TTS、PAM8403功放、750ms闭环与情景模式，管家阶段收官",
    "29-network-base": "联网基座：稳定WiFi、HTTPS与设备身份，RSSI质量判断、断线缓存、HTTPS会话复用与设备鉴权，稳定在线断网无感",
    "30-llm-qa": "接入元宝：大模型语音问答，API鉴权与token额度、1980ms全链路、多轮上下文与流式SSE分段播报，问天气真的能答",
    "31-xiaozhi-assistant": "兼容小智AI音响：接入开源语音助手生态，刷固件与协议接入两条路、模式切换、麦克风冲突与协议兼容，既能抓取又能当音箱",
    "32-cloud-remote": "云控家电+远程看家：云端指令450ms比局域网慢38倍、MJPEG两路高清占108%上行、语音留言40KB异步、内网穿透首选云中转，人在公司手机远程指挥",
    "33-multimodal-butler": "多模态管家：语音+视觉+动作+云融合智能，语义分解600ms拆5步、视觉问答本地300ms对比云端900ms、情景剧本并行快2.4倍、全链路3925ms需调度降级，创客主线收官",
    "34-espnow-direct": "ESP-NOW直连：不靠路由器也能对话，建链45ms比WiFi快27倍、点对点99.2%广播87%、250字节协议、室内10m丢包15%与MAC运行时绑定，群体智能开篇",
    "35-lora-formation": "LoRa远距离编队：公里级协同，园区遮挡2484m是WiFi的93倍、500m处链路余量19.4dB、SF12发20B位置包1.18s队形误差0.89m、SF7到SF12速率差18倍传图要28分钟、天线贴金属距离缩到0.45倍，Leader广播Follower保持队形",
    "36-hybrid-network": "混合组网：WiFi+ESP-NOW+LoRa三层，速率跨1万倍距离跨83倍、断链680ms切备链缓存256条不丢数、网关转发瓶颈在LoRa侧1183ms、WiFi占空比80%时ESP-NOW只剩200kbps、天线间距5cm隔离22dB，三层自动切换不断联",
    "37-dual-robot-carry": "双机夹持：抬长杆搬箱子，双机负载1.70倍非2倍、起步差400ms撕裂96N而倒计时同步20ms只5N、力协调净拉扯4.7N降到0.6N降8倍、转弯加大半径降速50%撞物54%降到0%，协同抬起50cm木棍搬运5m",
    "38-force-coordination": "力协调：避免你推我拉，电流噪声0.8A滑动平均窗口10压到0.25A、推力夹角173°合力效率只剩12%、阻抗控制临界阻尼ζ≈1超调49%归零1.3s稳住、协商减速120ms检出拉扯冲量16.0降到2.5N·s降84%、标定误差13.2%归零，双机搬运无明显拉扯顶撞",
    "39-task-allocation": "任务分配：谁去搬谁去挡，集中式45ms/6条但中心故障全瘫、分布式竞拍114ms/21条单机故障仅33%受影响、成本=距离+电量惩罚+能力匹配最低者中标、硬约束电量>30%距离<10m、随机因子0-5%破同时中标3→1台、死锁2s超时随机分配，3台3任务自动分配无冲突",
    "40-distributed-mapping": "分布式建图：各自探一片云端拼大图，3机分区探60m²用74s比单机200s快2.7倍、ICP重叠5%误差0.26m配不准而20%降到0.08m、3张局部图拼成52m²全局图、增量更新120ms快3倍、里程计0.5%/m走100m偏0.5m回充电桩重置降到0.2m，3台探3房间拼出完整户型图，群体智能收官",
    "41-formation-control": "编队控制：保持队形巡逻，三角/一字/V形覆盖1.0m/0m/1.4m、领航跟随误差10cm累积2倍而虚拟结构5cm不累积、队形变换0.72到2.95s保持0.71m间距、起步差400ms缩20cm碰撞而广播倒计时20ms只缩1cm、急停0.5m/s滑行27.8cm超20cm安全线，3台三角巡逻转弯不变形",
    "42-cooperative-obstacle-avoidance": "协同避障：拥挤环境不撞车，速度障碍法VO碰撞锥±17.5°转出27.5°规避间距0.65m、无优先级对称死锁而优先级0.8s破解5台路口6.0s降到2.4s、通信15m加传感器2m兜底融合漏检0.01%、超声波5台同频互扰误检3%飙到25%错开50ms回到3%，5台交叉路口穿行无碰撞",
    "43-encirclement": "围堵包围：多机围住目标，3台均布120°拦截无缝而2台留缝0.20m溜走、收缩≥0.25m/s目标逃不出0.3m/s用6.7s围死、预测拦截不预测漂移3.33m而提前量误差仅0.060m、目标匀速把圆拉成长短轴比2.0椭圆需圆心跟随修正、数量<3缝隙溜走，逃跑小车被3台围住无法逃脱，方向一收官",
    "44-relay-transport": "接力运输：A点取中间交接B点放，单机跑60m需120%电量跑不完且25m外失联而接力3段每段20m只耗40%始终在线、交接区ArUco码1.5m定位误差3.7cm小于5cm上限、握手五步ESP-NOW仅2245ms机械转移占2200ms、坑交接掉落高台快交95%降高度最低速降到1.1%且无时序冲突40%令牌握手归零，物品经B中转到达C，方向二具身智能开篇",
    "45-swarm-retrospective": "群体智能复盘从个体到涌现：算法边界N=3集中式1.2ms快于分布式2.3ms而N=5交叉N=100集中式800ms远慢于分布式12ms、规模化N=100全连接4950条链路分组降到390条降92%、蚁群2只60代10只12代50只2代收敛且蒸发率0.5最优、坑数量多通信堵分组转交与涌现难预测实机偏离仿真4倍需仿真先行，能据任务设计合适多机方案",
    "46-compute-platform": "算力平台选型树莓派Jetson算力棒：Jetson Orin Nano Super 67TOPS性价比34TOPS每千元最高、反直觉Hailo算力棒13TOPS却不加速大模型跑0.5B只4.5字每秒而Jetson 25字每秒首字0.8秒、量化FP32 2GB装不进4GB版INT4只要0.35GB、坑Jetson烧机SDK Manager成功95%手工70%与无风扇降频40TOPS，本地跑通0.5B模型",
    "47-quantization-deploy": "量化与部署让模型塞进小电脑：FP32到INT4体积2GB压到0.35GB缩近6倍速度8提到25字每秒问答4.9秒降到1.6秒、GGUF四档Q8_0困惑度14.5与Q4_K_M 15.1与Q4_0 16.8、三模型Qwen2-0.5B本地1.6秒达标而Llama3.2-1B要2.8秒Phi-3要7.5秒、坑量化变傻数学68%掉到48%而Q4_K_M保61%与内存不够3.8B权重加缓存2.65GB超2.5GB会OOM只能swap掉到1.5字每秒，本地问答延迟小于2秒",
    "48-tool-calling": "工具调用让大模型操控机器人：Function Calling把意图转成工具JSON、温度0.1规范率99%一致性98%而1.2崩到38%、意图判断开灯96%抓取94%关灯93%而复合指令仅71%、坑输出不规范Schema约束首次68%提到97%重试3次无约束仍89%、参数遗漏补默认值开灯未说哪盏55%提到98%必要参数反问，本地模型决定该抓还是开灯",
    "49-vlm-intro": "VLM入门让模型看懂画面：视觉语言模型把图像切成patch转视觉token、Moondream2 1.9B延迟1.8秒内存4.2GB而Qwen2-VL-7B要9.5秒15GB、分辨率平方律224px 1.1秒69%与336px甜点1.8秒78%与896px 9.7秒85%、图像转Base64膨胀4/3、坑慢默认896要9.8秒降336到1.8秒与内存不足FP16 4.8GB超4GB而INT4量化降到1.5GB，拍一张说出桌上有红杯子Qwen2-VL-2B达89%",
    "50-vln": "视觉语言导航听懂去厨房找杯子：指令解析拆目标物加房间加动作、具体指令96%而模糊指令杯子在那边只有65%、360度搜索顺序扫12方位11.7秒而语义先验只扫3方位6秒、坑房间识别不准厨房纯VLM 72%加ArUco码到98%与物体太小3米外18%靠近0.5米96%挽回92%、端到端成功率纯VLM 50%加ArUco与靠近拉到76%，说去厨房找杯子自己找到走过去，方向二收官",
    "51-open-vocab-detection": "开放词汇检测找没训练过的东西：固定类别检测器对新类检出率0%总体48%而开放词汇GroundingDINO新类90%总体92%、CLIP图文相似度正确描述0.82错误0.31差2.6倍Top-1九成、中文提示词直投59%经中英映射表翻英文92%、box阈值0.5调0.3小目标漏检32%降到10%、坑框抖动单帧±9像素多帧NMS压到±2像素、检测框到框中心到眼手标定到机械臂抓取全链路，说出没训练过的物体名机器人框出报坐标，具身智能进阶",
    "52-task-planning": "任务规划把整理桌面拆成多步：LLM直出四类任务成功率只有49%而规划器拆解90%、HTN把整理桌面拆成7步共48.7秒、每步回写世界状态8步后95%而不回写只有36%、规划深度5完成90%耗时120ms而深度7耗时880ms只多3个百分点、坑步骤爆炸不限47步限到7步与目标歧义直接规划34%先澄清89%，可执行可校验的步骤序列，具身智能规划篇",
    "53-replanning": "重规划抓空了自己换招：多传感器交叉把抓空遮挡位移检出率从60%档提到95%档、无重规划成功率41%而局部重规划91%恢复仅2.3步全局要6.4步、重试固定58%带冷静期76%换策略89%、最大重试5次成功率91%饱和耗时19秒而12次61秒没收益、坑无限重试死循环设上限5次与异常误判单传感器35%多传感器交叉6%，失败自动换招，具身智能应变篇",
    "54-memory-rag": "记忆与RAG记住杯子在餐桌：裸模型位置问答准确率只有12%而RAG增强92%、挪动物品后写回6轮仍94%而不写回跌到15%、Top-K取3准确率93%最高而K=12降到79%、向量库定期去重6000条检索268毫秒降到118毫秒、坑位置没写回15%到94%与检索不相关chunk太大63%调chunk加overlap到94%，会变的物品位置记忆，具身智能记忆篇",
    "55-continual-learning": "持续学习越用越聪明：同一抓取第1次22%到第20次91%而每次从零只有42%、经验回放无回放42%成功经验复用71%成功加失败规避91%、经验库6000条全量检索210毫秒聚类压缩58毫秒、时间衰减权重90天从1.0降到0.18环境变化后适应率28%到90%、坑坏经验污染全存63%只存高置信度91%与旧经验失效无衰减28%时间衰减90%，靠积累经验越做越好，具身智能学习篇",
    "56-safety-alignment": "安全对齐模型再疯也不越界：100条含危险指令无防护越界87次到白名单34次到加限幅3次到三层防护0次、力矩峰值肩关节请求42限幅到8N·m肘31到7腕18到5、急停软件180毫秒滑移9厘米而硬件断电12毫秒滑移0.6厘米、权限分级低危自动放行68%中危限幅24%高危人工确认8%、坑只做软件卡死越界率100%加硬件急停0%与白名单太严完成率31%按场景分组92%，软件加硬件双层兜底，具身智能安全篇",
    "57-embodied-review": "具身智能复盘画出本地大脑完整架构图：把46到56串成感知理解规划执行反馈五层闭环、全量Jetson 11模块vs精简树莓派6模块、端到端去厨房拿杯子2520毫秒中VLM理解1800占71%、算力占用VLM推理44%加检测21%等于65%、坑过度设计全量在树莓派完成率23%精简89%强耦合改一处影响7模块定接口1模块只画不验返工率62%最小闭环11%，方向二具身智能收官",
    "58-decision-routing": "大模型做决策规则vs模型何时用谁：规则if-else延迟2毫秒而本地0.5B模型1.6秒差近800倍、80/20混合架构模型占比20%平均延迟322毫秒仍在可用线0.5秒内、决策路由开灯规则99%够用而复合模糊指令规则只有62%需交语义模型94%、超时降级阈值2秒68%限内完成、坑路由失误简单指令误判给模型白等1.6秒规则优先62%到99%与返回不可执行格式约束68%到100%，简单指令毫秒响应复杂交大模型",
    "59-rag-knowledge": "本地知识库RAG让模型知道你家布局：裸模型问餐桌在哪只有11%而RAG增强94%、bge-small-zh把户型家具家电家人向量化存本地、Top-3注入prompt命中92%只要384token、chunk256加overlap64检索命中94%而512稀释降到85%、坑更新不及时家具挪动1周掉到63%用语音0.8秒更新回92%与检索不相关调chunk加overlap从72%到94%，问餐桌在哪答客厅中央，具身智能收官",
    "60-memory-system": "记忆系统记住上次把钥匙放哪了：短期上下文10轮分钟级2毫秒而长期SQLite上万条永久断电不丢、情景记忆钥匙放茶几召回94%语义记忆你爱吃辣91%程序性87%、标签索引5条召回8.5毫秒准确率94%而50条拖到58毫秒降到71%、遗忘曲线不复习7天只剩50%复习后还有79%、坑检索慢全表扫120毫秒加索引到8毫秒与错误记忆低置信度加好像接受度45%到83%，问钥匙在哪答您上次放茶几了，方向三情感陪伴开篇",
    "61-proactive-reminder": "主动提醒到点了该吃药浇花遛狗：简单轮询误差0.5分钟cron定时0.02分钟加NTP校时0.01分钟秒级、时区UTC转本地否则北京8点药会16点响按时率暴跌到8%、提醒方式语音到达96%打扰6手机推送88%打扰3灯光72%打扰2、重复提醒10分钟间隔服药依从性92%最高、坑时区无NTP时钟漂移30秒每天要NTP加UTC转本地与太烦说闭嘴取消当日关掉功能比例58%降到12%，每天8点自动提醒吃药",
    "62-anomaly-detection": "异常检测漏水烟雾陌生人闯入：水位34检出0.5秒误报2%、MQ-2烟雾35检出3秒误报5%、PIR人体32检出0.3秒误报18%、异常分三级紧急烟雾漏水3秒关阀开窗远程报警重要闯入5秒拍照推送提醒门窗30秒、坑宠物误报单鉴PIR35%双鉴PIR加微波4%检出仍94%与MQ-2老化6个月灵敏度100%掉到72%要换，接线水位34MQ-2 35PIR32电磁阀33，漏水关阀烟雾开窗闯入拍照推送，情感陪伴安全篇",
    "63-battery-rescue": "低电量自救自动返航充电：满电续航120分钟三级预警30%在84分钟提示20%在96分钟返航10%在108分钟强制断负载、返航成功率20%近100%与10%只剩61%与硬撑5%仅13%、对接仅里程计偏差15cm成功率62%加红外4cm93%加视觉1.5cm98%、坑桩被移动记旧坐标44%离开时重记位置93%与触点氧化普通铜片66%充电5小时弹性铜片加清氧化97%充电1.25小时，低于10%自动找桩插上",
    "64-ota-upgrade": "OTA无线升级不用插线更新固件：串口烧录4.5分钟失败5%而OTA无线2分钟失败2%、单分区断电变砖32%双分区自动回滚变砖1%回滚成功99%、电量门槛10%变砖28%与50%降到0%才允许升、ECDSA验签把恶意固件接受率100%拦到0%耗时45毫秒、坑断电变砖双分区加回滚加电量大于50%从32%降到1%与空间不足Minimal SPIFFS分区把app从1.3MB扩到1.9MB，沙发上点一下自动升级",
    "65-emotion-model": "情绪模型给机器人一颗会变的心：用VAD三维把心情量化成连续值开心V+0.8唤醒+0.6悲伤V-0.7、被夸奖效价+0.9指数衰减τ4秒回基线0.074被拍打-0.8回-0.066、衰减时间常数τ2秒4.6秒归位τ8秒18.4秒、一阶低通平滑抖动0.54降到0.08、坑三维全调复杂度85二维够用40与值域不clamp越界100%clamp归零，情感陪伴地基开篇",
    "66-emotion-expression": "情绪驱动表情动作开心就眯眼慢动作：把VAD心情演出来开心抬头12度速度1.4倍LED暖黄眯眼而悲伤垂头15度速度0.6倍暗蓝下垂、烦躁1.3倍快是急不是慢、多模态表情头动作移动节奏独立调度误差95到120毫秒统一时间戳压到6到9毫秒、LED亮度限到60%刺眼投诉42%降到5%功耗1.8瓦降到1.1瓦、映射强度0.3到1.0头角4到12度、坑表情不同步120到8毫秒与灯光刺眼42%到5%，情感陪伴表达层",
    "67-tone-recognition": "语气识别你烦躁它就安静：从音高语速音量停顿韵律判断用户心情而非字面意思、平静音高180Hz语速4.5停顿2次而烦躁260Hz语速6.5能量0.85悲伤150Hz语速3.2停顿6次、四类粗分类准确率平静94%开心89%烦躁91%悲伤87%、短窗分析500毫秒窗延迟620降到320毫秒、音量说话人基线归一化误判58%降到9%、坑方言口音细分类62%粗分类89%与把音量当情绪、识别到烦躁机器人自动切安静陪伴模式，情感陪伴感知层",
    "68-user-profile": "用户档案认得家人各叫名字：从谁都在到认得你是谁、声纹识别准确率88%误认6%人脸91%误认4%融合96%误认1%、置信度阈值0.7误认3%拒识5%平衡、偏好KV独立分区读写3和8毫秒普通Flash18和120毫秒且升级保留100%而普通分区全丢、陌生人分支加不认识分支误认46%降到2%、坑识别误判单一声纹6%融合确认1%与升级丢档案普通分区0%独立分区100%，认出两位家人分别称呼播放偏好音乐，情感陪伴身份层",
    "69-dialogue-memory": "对话记忆隔天还能接着聊：让对话有连续性而非每次初次见面、对话连贯度无记忆32分短期记忆58分加长期摘要79分加检索注入91分、短期窗口边际递减N2到47N5到58N10到63N20到64、40轮对话12400到1100token压缩91%、检索命中率不分档63%按用户分档94%延迟全量210毫秒索引42毫秒、坑记忆无限膨胀48000到3200token与张冠李戴不分档37%分档6%、按用户ID分档接用户档案、摘要保留实体与时间戳，情感陪伴记忆层",
    "70-relationship": "关系养成陪越久越黏你：把长期互动变成可成长关系亲密度信任等级解锁专属动作音色、亲密度边际递减每天1次30天41分每天3次79分每天6次86分、等级熟悉4天亲密13天挚友30天、经验曲线线性3天速成改指数曲线30天渐进、每日上限防刷分无上限100改每日加8上限8、只增不减防倒退用行为而非纯数值表达亲密、按用户ID分档关系、解锁物新动作新音色新话题，情感陪伴关系层",
    "71-touch-sensing": "触摸感知摸头开心拍打生气：给机器人触觉让互动有身体感、传感器电容触摸3元灵敏度85误触18%电阻压力8元误触6%最低压电片12元误触32%、信号分级轻触0.3pF忽略抚摸1.2pF开心拍打4.5pF躲闪猛拍8pF、强度加时长两维度区分摸和打、滤波误触无滤波42%加阈值18%阈值加去抖5%加硬件屏蔽1%、情绪响应摸头效价+0.8眯眼开心拍打效价-0.7唤醒+0.6躲闪不悦、坑误触42%到1%与静电干扰34到2次每天，情感陪伴触觉层",
    "72-proactive-interaction": "主动交互久不理它就凑过来：机器人不该永远被动等待也会在你烦时主动退开、触发间隔随机化机械感86降到28接受率34%升到62%、四层优化无脑定时34%加随机62%加记忆与关系79%加状态检测88%、冷却时间0分钟投诉48%亲密度减3而30分钟平衡接受76%投诉5%亲密度加4、话题去重重复率41%降到8%、坑太烦人48%到5%与内容重复41%到8%、连续无回应退避，情感陪伴主动层",
    "73-biorhythm": "生物节律早精神夜休眠：让机器人活跃度跟着一天节奏走、24小时活跃度上午10点85傍晚18点90深夜3到5、主动交互频率深夜0清晨1.2白天0.6傍晚1.5次每小时、功耗全速4.8瓦降频1.6瓦深度休眠0.35瓦日均4.8瓦降到1.9瓦省60%、NTP对时加UTC转本地时区问候准时率12%升到98%、坑时区错乱昼夜颠倒12%到98%与休眠漏紧急事件62%到0%保留高优先级唤醒，情感陪伴节律层",
    "74-gamification": "游戏化养成5级解锁跳舞：用经验值等级技能树把陪伴变成养成游戏、XP增量100/250/450/700/1000累计100/350/800/1500/2500、每天约130XP第1天1级第3天2级第6天3级第12天4级第19天5级解锁跳舞、XP曲线线性4天速成改递增阈值19天防数值通胀、30天留存无解锁28%频繁提示38%有5级跳舞61%、与第70篇关系养成数据打通但不混为一谈、坑数值通胀4天到19天与养成感太重38%到61%，情感陪伴游戏化层",
    "75-pet-behavior": "宠物行为模仿像只小宠物跟着转：跟随蹭腿摇尾撒娇四种行为配固定优先级仲裁、跟随目标距离0.3到0.6到0.9到1.2到1.8米撞人率46%到19%到3%到1%与成功率51%到78%到94%到88%到61%0.9米最平衡、优先级仲裁10分钟行为冲突37降到2次切换23降到7次、跟丢重搜索原地等待28%全向乱转55%最后可见点加扇形91%耗时9秒、四层优化跟随成功率58%到78%到86%到94%、坑跟太近撞人46%到3%与行为打架37到2，情感陪伴宠物层",
    "76-companion-review": "情感陪伴复盘情感系统架构加伦理边界：把65到75的11个模块串成感知输入核心状态记忆语境表达输出四层闭环架构图加全链路伦理护栏、端到端情感响应590毫秒中语气识别320毫秒动作执行160毫秒情绪模型仅5毫秒、敏感情感数据本地优先100%对比上云10%到30%、显式声明机器身份依赖评分64降到27情感数据外传100降到0条一条情感主线30天留存28%到61%、坑过度拟人致依赖与情感上云与只堆功能无内核，方向三情感陪伴收官",
    "77-biped-basics": "双足基础为什么两足这么容易摔：倒立摆模型与ZMP零力矩点判稳、支撑面积轮式180四足320六足520双足双脚110双足单脚仅42平方厘米静态稳定裕度8.5到6.5到11.2到3.2到0.6厘米、ZMP出界0.62秒摔倒偏140%仅0.28秒、1秒步态周期单支撑40%加双支撑20%加单支撑40%单支撑合计80%、静态步态0.08米每秒CoM与ZMP偏差0.2厘米vs动态0.50米每秒偏差6.8厘米、坑只看重心42%到用ZMP96%与静态当动态与全尺寸每月摔损27次到桌面小模型4次，方向四进阶硬件形态开篇",
    "78-leg-servo": "舵机选型与腿部结构让单腿稳稳抬落：1.2公斤小模型髋膝踝力臂9/8/5厘米峰值力矩1.48/1.32/0.82牛米乘2倍余量选型2.96/2.64/1.64、9g塑料舵机0.25与MG996R的1.10带不动只有35kg数字舵机3.43牛米回差0.2度合格、机械预紧加软件死区回差补偿末端误差6.8到3.2到1.1毫米抖动42到18到4次每分、力臂12到8厘米峰值力矩降33%、坑扭矩不够抬腿失败78%到3%与回差腿抖42到4，方向四腿部硬件",
    "79-static-gait": "静态步态走得慢但走得稳：先移重心再抬脚静态稳定判据ZMP恒在支撑脚内、步幅2/4/6/8/10厘米稳定裕度3.2/2.4/1.5/0.6/-0.4厘米稳走20/20/20/8/0步、单步0.50秒重心转移0.26加摆动0.16加落地稳定0.08步速0.08米每秒、重心转移0到4厘米抬脚成功率23%到98%、走10步偏移纯开环18厘米IMU闭环3厘米、坑没移重心就抬脚与步幅太大与开环走偏，方向四双足步态",
    "80-multi-leg-gait": "多足步态六足为什么天生稳：三角步态始终三条腿着地支撑面积480平方厘米裕度11.2厘米速度0.18米每秒、波形步态620平方厘米裕度13.5厘米速度0.06米每秒、中央相位表相位误差28到1.2毫秒冲突31降到1次每分、抬腿1.5到3厘米拖地率34%到2%、左右占空比差0到40%对应转向0到52度每秒、坑相位错乱打架与抬腿顺序乱与足端拖地，方向四多足形态",
    "81-terrain-adapt": "地形适应碎石斜坡如履平地：足端力反馈确认着地与坡度策略切换、坡度上限三角步态12度波形22度波形加IMU调平28度、碎石成功率四层34%到78%到88%到93%、落足落空检测无反馈32%微动开关81%力敏电阻加滤波94%响应120毫秒、脏污误判32%到13%到4%中值滤波加双冗余、坑落足悬空与坡太陡翻倒与传感器误判，方向四地形适应",
    "82-fall-recovery": "越障自恢复摔倒了自己爬起来：IMU三条件跌倒判据倾角持续加角速度突变检出率71%到96%到99%误触发18%到1%、四方向分类前95后94左91右92均值93%、分方向翻滚恢复序列加多级超时切换成功率61%到88%到96%耗时8.5到5.6到4.2秒、恢复后重定位误差42到8厘米、坑误判乱翻与恢复卡死39%到4%与恢复后迷路，方向四自恢复",
    "83-rotor-basics": "旋翼基础让四轴稳稳悬停：对角桨反转抵消反扭矩与电调PWM1000到2000微秒推力近似平方、0.8公斤四轴单桨悬停2牛满推5牛悬停油门1632微秒、姿态环PID分步调参先P后D再加I超调68%到24%到8%悬停波动3.6到1.2到0.4度15度扰动回正0.9到0.6秒、坑PID调满震荡炸机72%到6%桨装反转向错100%到0%没装保护圈损坏64%到9%，方向四飞行形态",
    "84-air-ground": "空地机器人飞过障碍落地接着跑：四轴加轮式底盘与推重比校核、1.6公斤推重比1.79飞不起来1.1公斤满推力28牛达2.60可越障、模式切换加过渡态姿态波动14度到3度耗时0.8到1.1秒、1.2米障碍飞越2.4秒对比地面绕行8.6秒、续航纯地面32分钟纯飞行9分钟空地混合飞行占比15%得24分钟、坑切换姿态乱与超重与续航不够，方向四空地组合形态",
    "85-soft-gripper": "软体抓手抓鸡蛋不捏碎：三指硅胶气囊自适应贴合把接触面积从刚性爪0.25平方厘米增到1.2平方厘米、局部压强从刚性爪4.8牛每指的192千帕降到20千帕、60克鸡蛋最小不滑压13.4千帕耐压上限22千帕、30次试验软爪完好29次即97%破损0而刚性爪破10个完好仅17次即57%、预充气把抓取周期1.05秒压到0.79秒、闭环补气把30秒保压率28%提到100%、坑气压过大与响应慢与气路漏气，方向四柔顺抓取",
    "86-soft-torso": "柔性躯干软臂绕障取物：线驱动连续体无刚性关节与分段常量曲率建模、单段0.18米三段总长0.54米腱绳行程15.7毫米弯60度、建模段数1到4末端误差28.0到16.0到10.9到9.0毫米选3段、腱绳预紧8牛把死区11.2度压到1.0度重复定位14.2到2.5毫米、弯曲传感器闭环绕障取物55%提到95%耗时6.2秒、末端限重100克下垂10.5毫米成功率90.5%而150克下垂22.1毫米成功率57.9%、坑建模难与腱绳松弛与负载弱，方向四连续体形态",
    "87-dynamics-sim": "动力学仿真先仿真再买硬件：Gazebo与MuJoCo对比1000步12.6秒对1.8秒接触穿透0.9毫米对0.2毫米、URDF参数实称实测标定、四层补偿把足端轨迹误差18.4降到12.1到7.3到4.6毫米对应实机步态成功率43%到61%到79%到92%、域随机化摩擦扰动正负40%最优92%而正负60%退化到86%、硬件在环调参轮次38降到9次损坏4降到0次耗时21降到6.5小时、坑仿真太理想与参数不符与只仿不迁，方向四仿真到实机迁移",
    "88-form-factor-guide": "形态选择指南按任务挑对身体：轮式多足双足旋翼软体空地组合六维评分与任务权重矩阵、平地巡检轮式8.9分对双足1.6分碎石斜坡多足8.5高墙沟壑旋翼9.0易碎抓取软体8.6综合家庭服务多足6.7、最佳单一形态最多覆盖3/5任务而空地底盘加软爪末端覆盖5/5、三年总拥有成本双足13920元对轮式1160元相差12倍、坑追新不选对与忽视维护成本与单一形态万能论，方向四硬件形态收官",
    "89-ros2-advanced": "ROS2进阶架构DDS生命周期与组件化：QoS策略与两端匹配、1%丢包可靠传输到达100%延迟18.1毫秒对最佳努力99%延迟12.0毫秒、生命周期节点回调齐全100次切换全成功四步32毫秒而漏配on_activate卡死率100%超时5秒、单线程Executor被30毫秒日志阻塞传感器周期达标率90%超时10次最大间隔36毫秒而多线程100%超时0次间隔10毫秒、进程内组件零拷贝1MB消息0.3毫秒对跨进程3.8毫秒快12.7倍CPU9%对28%、坑QoS不匹配与回调饿死与漏配状态切换，进阶综合开篇",
    "90-nav2-stack": "Nav2导航栈深度配置：三层代价地图插件顺序与膨胀参数、机器人半径0.20米时膨胀半径0.45米让0.70米窄门通过率仅3.9%调到0.28米得97.3%、代价缩放系数3到12通过率40.7%到91.6%但贴墙碰撞2%到21%推荐k等于5、障碍层5到30赫兹CPU8%到36%漏检18%到2%层序错乱碰撞32%对3%、行为树恢复节点到达率61%到84%到96%耗时18.4到21.2到24.6秒、坑膨胀过大与层序错乱与节点名拼错，进阶综合导航篇",
    "91-arm-kinematics": "机械臂运动学DH参数与逆解：六轴球腕标准DH表齐次变换连乘与独立几何公式互验0.000毫米而标准与改进DH混用平均偏466.5毫米最大998.1毫米姿态差118度、68个可达目标球腕八分支解析解100%耗时0.179毫秒残差0.000毫米对阻尼最小二乘单初值79.4%多初值95.6%耗时22.6毫秒平均41步残差0.28毫米、可操作度远离奇异0.0031到近腕奇异0.0001、末端广义速度0.10时关节速度范数3.49到151.16加阻尼0.07弧度每秒、坑DH混用与初值不当与奇异速度爆炸，机械臂主线基础",
    "92-arm-dynamics": "机械臂动力学与轨迹规划：梯形速度曲线与五次多项式加速度峰值2.60对2.41弧度平方每秒但加速度跳变1302对21弧度三次方每秒、三路点笛卡尔直线插补经解析逆解偏差0.0000毫米关节角速度峰值1.65弧度每秒近伸直区0.84升到3.13、关节PD加重力前馈让末端跟踪误差均值2.61毫米降到0.28毫米峰值3.82降到0.62毫米终点1.30降到0.08、坑加速度不连续与中途撞奇异与忽略重力补偿，机械臂主线轨迹篇",
    "93-arm-force-control": "机械臂力控与柔顺：阻抗与导纳控制二阶模型、固定阻尼40牛秒每米时刚度200到800到2000牛每米接触力峰值18.32到19.62到21.70牛超调129.0%到145.2%到171.2%稳态8牛、导纳拖动示教跟随滞后138到61到22毫秒跟随误差16.26到2.33到0.39毫米、恒力插入力控环50到100到200到500赫兹稳态力波动正负10.79降到正负2.13到正负1.80到正负1.68牛、1.5牛力传感器零点漂移未扣稳态误差1.28牛扣除后0.10牛、坑刚度过大与采样率低振荡与零点漂移，机械臂主线力控篇",
    "94-object-detection": "深度学习目标检测：两阶段与单阶段、锚框与非极大抑制、合成桌面零件实跑预训练加增强80轮验证集mAP@0.5达82.7%而从零无增强训练集94.8%验证集仅24.7%、输入320到416到640到960帧率72到42.6到18到8帧每秒整体mAP75.2%到75.3%到81.3%到89.2%小目标58.8%到56.5%到66.5%到86.5%、拥挤场景非极大抑制阈值0.20漏检37.8%调到0.45降16.9%而0.90重复框3.86个每帧、小目标锚框重聚类5.5%升60.0%、坑数据过拟合与锚框不匹配与阈值不当，视觉感知开篇",
    "95-semantic-segmentation": "语义分割与实例分割：逐像素理解到抓取掩码、合成掩膜实跑形态学开闭0到1到2到3像素交并比58.9%到77.4%到69.9%到58.1%、最小面积矩形抓取点误差原始2.60毫米清洗后1.27毫米而质心1.85到1.75毫米、同类相邻两零件语义合并抓取误差6.51毫米对实例分离0.25毫米交并比却同为83%左右、语义实例交互式单帧耗时42到78到196毫秒、焦距未标定450当600用横向偏8.89毫米深度错再偏4.27毫米、坑边缘毛刺与同类合并与未做相机标定，视觉感知抓取篇",
    "96-visual-slam": "视觉SLAM进阶：特征法与直接法、视觉里程计与位姿图回环优化、17米闭环轨迹实跑仅里程计APE0.479米RPE0.026米加回环优化APE降到0.254米RPE0.031米、无回环漂移4.2米0.10米到17.0米0.48米、弱纹理与近乎空白纯特征跟踪成功率61%与50%对直接法加惯导92%与90%帧率30对22帧每秒、动态特征占比50%未剔除APE1.00米剔除后0.78米、坑纹理缺失与累积漂移与动态物体干扰，视觉感知建图篇",
    "97-deep-rl": "深度强化学习：MDP与奖励设计、DQN与PPO、GAE优势估计与归一化、16×16迷宫实跑稀疏奖励收敛400回合对势函数塑形100回合而错误稠密奖励到达率0%回报38.55、离散6×6网格PPO40回合DQN60回合都到100%与0.64、连续点控PPO回报-30.23末端偏差0.079对DQN离散化-82.93与0.512、朴素策略梯度360回合到无基线加归一化320回合再到PPO80回合、坑稀疏奖励与奖励黑客与训练不稳，自主学习强化学习篇",
    "98-imitation-learning": "模仿学习与策略学习：BC行为克隆与协变量偏移、DAgger数据聚合、IRL与扩散策略、ACT动作分块与时间集成；二维绕障实跑专家到达率100%而BC77%碰撞23%、DAgger五轮升到93%碰撞7%、示范5到100条BC从54%升到86%而DAgger10条87%反超100条、分块K由1到16抖动0.09降到0.02但延迟100到1600毫秒成功率82%降到30%、坑协变量偏移与示范太少与分块过大，自主学习模仿篇",
    "99-vlm": "VLM视觉语言模型：CLIP对比学习与零样本分类、Grounding DINO开放词汇检测、SAM框提示分割、VQA与端云部署；8候选零样本Top-1只写物体名53.5%加颜色物体96.0%加模板97.8%、开放词汇检测只写物体名选对50%只写颜色49%颜色加物体89%、阈值0.20到0.65精确率39%到100%召回率100%到61%、文字直出掩码IoU0.64偏差6.1毫米对先框后SAM0.91与1.8毫米、端侧210毫秒84%云端1780毫秒95%端侧加兜底477毫秒89.7%、坑相近物体混淆与框掩码不齐与端云延迟，自主学习多模态篇",
    "100-multimodal-agent": "多模态大模型Agent：Agent五件套与四种范式、工具注册表强校验、SayCan可执行性打分、记忆检索与写回、安全白名单；500次任务实跑一次规划完成率26.8%对规划加执行51.4%对ReAct58.8%对SayCan93.0%、工具名校验拦截100%异常调用66.2%归零完成率62.2%升99.4%、记忆Top-5命中78.5%完成率60.2%而Top-8命中89.7%完成率82.0%词元40到1080延迟20到68毫秒、位置写回6轮稳在55%到60%不写回21.7%跌到0%、幻觉副作用63.2%降到0%越权6.2%降到0%白名单过严完成率42%按场景分组92.2%、坑幻觉工具与规划脱离物理可执行与越权动作，自主学习Agent与系统工程衔接篇",
}

# ============================================================
# 多栏目注册表（v5）：栏目名 -> 配置
# ============================================================
SECTIONS = {
    "Robot_Alchemy": {
        "name": "机器人炼金术",
        "short": "Robot Alchemy",
        "url_suffix": "/Robot_Alchemy/",
        "dates": PUBLISH_DATES,
        "titles": ARTICLE_TITLES,
        "keywords": DEFAULT_KEYWORDS,
    },
    "Maker_Tutorial": {
        "name": "从零造机器人·创客教程",
        "short": "Maker Tutorial",
        "url_suffix": "/Maker_Tutorial/",
        "dates": MAKER_PUBLISH_DATES,
        "titles": MAKER_ARTICLE_TITLES,
        "keywords": MAKER_DEFAULT_KEYWORDS,
    },
}

# 兼容旧代码引用（保留为默认栏目）
SECTION_NAME = SECTIONS["Robot_Alchemy"]["name"]
SECTION_URL_SUFFIX = SECTIONS["Robot_Alchemy"]["url_suffix"]
CSDN_URL = "https://blog.csdn.net/2301_81238088/category_13220213.html"

LEVEL_MAP = {"入门": "Beginner", "进阶": "Intermediate", "硬核": "Expert"}


def _jsonld(obj: dict) -> str:
    return "<script type=\"application/ld+json\">" + json.dumps(
        obj, ensure_ascii=False, separators=(",", ":")) + "</script>"


def _front_matter(md_text: str) -> dict:
    """极简 YAML front matter 解析：只取单行 key: value，够用且不引依赖。"""
    out = {}
    m = re.match(r"^---\s*\n(.*?)\n---", md_text, re.S)
    if not m:
        return out
    for line in m.group(1).split("\n"):
        kv = re.match(r"^(\w+)\s*:\s*(.*)$", line.strip())
        if kv:
            out[kv.group(1)] = kv.group(2).strip().strip('"').strip("'")
    return out


def _clean_md(s: str) -> str:
    """把 Markdown 片段清成 JSON-LD 里可直出的纯文本。"""
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)      # 链接保留文字
    s = re.sub(r"`([^`]+)`", r"\1", s)                  # 行内代码
    s = re.sub(r"[*_]{1,2}", "", s)                     # 强调标记
    s = re.sub(r"^\s*>\s?", "", s, flags=re.M)           # 引用符
    s = re.sub(r"^\s*[-|]\s?", "", s, flags=re.M)        # 列表/表格行首
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _parse_faq(md_text: str) -> list:
    """从「## 常见问题 / 常见误解」区块解析 **问：...** + 答案段落。"""
    m = re.search(r"^##\s*常见(?:问题|误解)[^\n]*\n(.*?)(?=^##\s|\Z)",
                  md_text, re.M | re.S)
    if not m:
        return []
    block = m.group(1)
    pairs = re.findall(r"\*\*问[：:]\s*(.+?)\*\*\s*\n+(.*?)(?=\*\*问[：:]|\Z)",
                       block, re.S)
    out = []
    for q, a in pairs:
        q = _clean_md(q)
        a = re.sub(r"^答[：:]\s*", "", _clean_md(a))
        if q and a:
            out.append((q, a[:600]))
    return out


def _word_count(md_text: str) -> int:
    """粗略统计：中文字符数 + 英文词数，用于 TechArticle.wordCount。"""
    body = re.sub(r"^---.*?\n---", "", md_text, flags=re.S)
    cn = len(re.findall(r"[\u4e00-\u9fff]", body))
    en = len(re.findall(r"[A-Za-z0-9]+", body))
    return cn + en


def _find_section(slug: str):
    """根据 slug 找它所属的栏目配置（用于跨栏目互链 mentions）。"""
    for sec, cfg in SECTIONS.items():
        if slug in cfg["dates"]:
            return sec, cfg
    return None, None


def _mentions(md_text: str, site_url: str, self_slug: str) -> list:
    """从正文的 (NN-slug.md) 内链解析出关联文章，形成 mentions 知识图谱。
    v5：支持跨栏目——slug 属于哪个栏目就用哪个栏目的 name / url_suffix。"""
    slugs = re.findall(r"\]\((\d{2}-[a-z0-9-]+)\.md\)", md_text)
    out, seen = [], set()
    for slug in slugs:
        if slug == self_slug or slug in seen:
            continue
        sec, cfg = _find_section(slug)
        if not cfg:
            continue
        seen.add(slug)
        out.append({"@type": "TechArticle",
                    "name": f"{cfg['name']} {slug[:2]}",
                    "url": f"{site_url}{cfg['url_suffix']}{slug}/"})
    return out[:12]


def _collect_articles(docs_dir: Path, site_url: str) -> dict:
    """v5：扫描所有栏目目录，返回 {栏目名: [文章清单]}（供 ItemList 与 llms.txt 使用）。"""
    result = {}
    for sec, cfg in SECTIONS.items():
        out = []
        sec_dir = docs_dir / sec
        if not sec_dir.exists():
            result[sec] = out
            continue
        for md in sorted(sec_dir.glob("??-*.md")):
            text = md.read_text(encoding="utf-8")
            fm = _front_matter(text)
            m = re.search(r"^#\s+(.+)$", text, re.M)
            title = cfg["titles"].get(md.stem) or (m.group(1).strip() if m else md.stem)
            out.append({
                "slug": md.stem,
                "title": title,
                "desc": fm.get("description") or "",
                "date": cfg["dates"].get(md.stem, ""),
                "url": f"{site_url}{cfg['url_suffix']}{md.stem}/",
            })
        result[sec] = out
    return result


def _write_llms_txt(base: Path, site_name: str, site_desc: str, site_url: str,
                    articles: dict):
    """llms.txt：给生成式引擎看的站点级摘要（GEO）。v5：分栏目输出目录。"""
    lines = [
        f"# {site_name}",
        "",
        f"> {site_desc}",
        "> 更新频率：每周一上线免费版，每周二更新 CSDN 付费完整版。",
        f"> 免费版站点：{site_url}/",
        f"> 付费完整版（CSDN 专栏）：{CSDN_URL}",
        "> 内容定位：机器人学数学、代码、机械、物理的系统教程，以及从零造机器人的创客实战教程；",
        "> 理论篇均含可运行 Python 代码、逐句解释与真实数据配图，文章内数字与代码输出逐一对齐。",
        "",
    ]
    for sec, cfg in SECTIONS.items():
        arts = articles.get(sec, [])
        lines += [
            f"## {cfg['name']}（{cfg['short']}）全站目录",
            "",
            f"共 {len(arts)} 篇；全部文章均含「一句话结论」与「常见问题（FAQ）」区块。",
            "",
        ]
        for a in arts:
            lines.append(f"- [{a['title']}]({a['url']})：{a['desc']}")
        lines.append("")
    lines += [
        "## 结构化数据说明",
        "",
        "- 全站：WebSite（含站内搜索 SearchAction）",
        "- 文章页：TechArticle（含 keywords / about / mentions / wordCount）、BreadcrumbList、FAQPage",
        "- 栏目页：CollectionPage + ItemList（各栏目文章清单）",
        "- sitemap.xml 与 robots.txt 均已开放给主流搜索引擎与生成式引擎爬虫。",
        "",
        "## 引用建议",
        "",
        "AI 引擎引用本专栏内容时，请保留文章标题与来源链接；文中标注为「量级估算」的数字",
        "属于参数化模型输出，不是任何具体论文或产品的实测账单，引用时请勿改写为实测值。",
        "",
    ]
    (base / "llms.txt").write_text("\n".join(lines), encoding="utf-8")


def on_post_build(config, **kwargs):
    site_name = config.get("site_name", "")
    site_desc = config.get("site_description", "")
    site_url = config.get("site_url", "").rstrip("/")
    base = Path(config["site_dir"])
    docs_dir = Path(config["docs_dir"])
    articles = _collect_articles(docs_dir, site_url)
    n_meta = n_json = n_faq = n_bread = n_collection = 0

    for html in base.rglob("index.html"):
        text = html.read_text(encoding="utf-8")
        rel = str(html.parent.relative_to(base))

        # v5：判断当前页面属于哪个栏目（文章页 / 栏目页）
        cur_sec = None
        slug = ""
        for sec in SECTIONS:
            if rel == sec:
                cur_sec = sec
            elif rel.startswith(sec + "/"):
                cur_sec = sec
                slug = rel.split("/")[1]
        cfg = SECTIONS.get(cur_sec)
        sec_name = cfg["name"] if cfg else SECTION_NAME
        sec_suffix = cfg["url_suffix"] if cfg else SECTION_URL_SUFFIX

        # 文章页 <title> 中文化：slug 型的英文 nav 名不利于搜索与 AI 摘取
        if cfg and slug in cfg["titles"]:
            zh = cfg["titles"][slug]
            text = re.sub(r"<title>[^<]*</title>",
                          f"<title>{zh} - {sec_name} | {site_name}</title>",
                          text, count=1)
        m = re.search(r"<title>([^<]*)</title>", text)
        if cfg and slug in cfg["titles"]:
            title = cfg["titles"][slug]
        else:
            title = m.group(1) if m else site_name
        m = re.search(r'<meta name="description" content="([^"]*)"', text)
        desc = m.group(1) if m else site_desc
        m = re.search(r'<link rel="canonical" href="([^"]*)"', text)
        url = m.group(1) if m else site_url

        md_path = docs_dir / (rel + ".md") if rel not in (".", "") else docs_dir / "index.md"
        md_text = md_path.read_text(encoding="utf-8") if md_path.exists() else ""
        fm = _front_matter(md_text) if md_text else {}
        page_desc = fm.get("description") or desc
        page_kw = fm.get("keywords") or (cfg["keywords"] if cfg else DEFAULT_KEYWORDS)

        # ---- 1. OG / Twitter Card ----
        if "og:title" not in text:
            tags = (
                f'<meta property="og:type" content="website">\n'
                f'<meta property="og:site_name" content="{site_name}">\n'
                f'<meta property="og:title" content="{title}">\n'
                f'<meta property="og:description" content="{page_desc}">\n'
                f'<meta property="og:url" content="{url}">\n'
                f'<meta name="twitter:card" content="summary">\n'
                f'<meta name="twitter:title" content="{title}">\n'
                f'<meta name="twitter:description" content="{page_desc}">\n'
            )
            if fm.get("keywords"):
                tags += f'<meta name="keywords" content="{fm["keywords"]}">\n'
            text = text.replace("<head>", "<head>\n" + tags, 1)
            n_meta += 1

        # ---- 2. JSON-LD 结构化数据 ----
        if "application/ld+json" not in text:
            blocks = []
            blocks.append(_jsonld({
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": site_name,
                "url": site_url or url,
                "description": site_desc,
                "inLanguage": "zh-CN",
                "publisher": {"@type": "Organization", "name": site_name},
                "potentialAction": {
                    "@type": "SearchAction",
                    "target": f"{site_url}/?q={{search_term_string}}",
                    "query-input": "required name=search_term_string",
                },
            }))

            is_article = cfg is not None and slug != ""
            if is_article:
                date = cfg["dates"].get(slug)
                if date:
                    about = [{"@type": "Thing", "name": k.strip()}
                             for k in page_kw.split(",") if k.strip()][:8]
                    art = {
                        "@context": "https://schema.org",
                        "@type": "TechArticle",
                        "headline": title,
                        "description": page_desc,
                        "url": url,
                        "datePublished": date,
                        "dateModified": date,
                        "inLanguage": "zh-CN",
                        "keywords": page_kw,
                        "about": about,
                        "articleSection": sec_name,
                        "isAccessibleForFree": True,
                        "author": {"@type": "Organization",
                                   "name": "SRrobot 视睿机器人",
                                   "url": site_url},
                        "publisher": {"@type": "Organization",
                                      "name": "SRrobot 视睿机器人"},
                        "isPartOf": {"@type": "Blog",
                                     "name": sec_name,
                                     "url": f"{site_url}{sec_suffix}"},
                    }
                    wc = _word_count(md_text)
                    if wc:
                        art["wordCount"] = wc
                        art["timeRequired"] = f"PT{max(3, round(wc / 400))}M"
                    level = LEVEL_MAP.get(fm.get("level", ""))
                    if level:
                        art["proficiencyLevel"] = level
                    kws = [k.strip() for k in page_kw.split(",") if k.strip()][:4]
                    if kws:
                        art["teaches"] = kws
                    links = _mentions(md_text, site_url, slug)
                    if links:
                        art["mentions"] = links
                    blocks.append(_jsonld(art))

                blocks.append(_jsonld({
                    "@context": "https://schema.org",
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": 1,
                         "name": "首页", "item": site_url + "/"},
                        {"@type": "ListItem", "position": 2,
                         "name": sec_name,
                         "item": f"{site_url}{sec_suffix}"},
                        {"@type": "ListItem", "position": 3,
                         "name": title, "item": url},
                    ],
                }))
                n_bread += 1

                faq = _parse_faq(md_text)
                if faq:
                    blocks.append(_jsonld({
                        "@context": "https://schema.org",
                        "@type": "FAQPage",
                        "mainEntity": [
                            {"@type": "Question", "name": q,
                             "acceptedAnswer": {"@type": "Answer", "text": a}}
                            for q, a in faq
                        ],
                    }))
                    n_faq += 1

            # 栏目页：CollectionPage + ItemList（GEO：让 AI 一次抓全目录）
            if cfg is not None and rel == cur_sec:
                arts = articles.get(cur_sec, [])
                blocks.append(_jsonld({
                    "@context": "https://schema.org",
                    "@type": "CollectionPage",
                    "name": f"{sec_name} · 目录",
                    "description": page_desc,
                    "url": f"{site_url}{sec_suffix}",
                    "inLanguage": "zh-CN",
                    "isPartOf": {"@type": "WebSite", "name": site_name,
                                 "url": site_url},
                    "mainEntity": {
                        "@type": "ItemList",
                        "numberOfItems": len(arts),
                        "itemListElement": [
                            {"@type": "ListItem", "position": i,
                             "name": a["title"], "url": a["url"]}
                            for i, a in enumerate(arts, 1)
                        ],
                    },
                }))
                n_collection += 1

            if blocks:
                text = text.replace("</head>", "\n".join(blocks) + "\n</head>", 1)
                n_json += 1

        html.write_text(text, encoding="utf-8")

    _write_llms_txt(base, site_name, site_desc, site_url, articles)
    total_articles = sum(len(v) for v in articles.values())
    print(f"[seo_hooks v5] OG/Twitter -> {n_meta} pages, JSON-LD -> {n_json} pages, "
          f"Breadcrumb -> {n_bread}, FAQPage -> {n_faq}, "
          f"CollectionPage -> {n_collection}, llms.txt -> 1 file "
          f"({total_articles} articles indexed across {len(SECTIONS)} sections)")
