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
    "81-rtos-realtime": "2026-12-10",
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
    "52-rag-knowledge": "2026-12-14",
    "53-memory-system": "2026-12-15",
    "54-proactive-reminder": "2026-12-15",
    "55-anomaly-detection": "2026-12-15",
    "56-battery-rescue": "2026-12-16",
    "57-ota-upgrade": "2026-12-16",
    "58-logging-debug": "2026-12-16",
    "59-privacy-security": "2026-12-17",
    "60-open-source": "2026-12-17",
    "61-small-batch": "2026-12-17",
    "62-injection-molding": "2026-12-18",
    "63-crowdfunding": "2026-12-18",
    "64-supply-chain": "2026-12-18",
    "65-product-certification": "2026-12-19",
    "66-packaging-logistics": "2026-12-19",
    "67-after-sales": "2026-12-19",
    "68-community-ops": "2026-12-19",
    "69-second-gen": "2026-12-19",
    "70-branding": "2026-12-19",
    "71-ros2-migration": "2026-12-20",
    "72-moveit2": "2026-12-20",
    "73-nav2-advanced": "2026-12-20",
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
    "52-rag-knowledge": "本地知识库RAG让模型知道你家布局：裸模型问餐桌在哪只有11%而RAG增强94%、bge-small-zh把户型家具家电家人向量化存本地、Top-3注入prompt命中92%只要384token、chunk256加overlap64检索命中94%而512稀释降到85%、坑更新不及时家具挪动1周掉到63%用语音0.8秒更新回92%与检索不相关调chunk加overlap从72%到94%，问餐桌在哪答客厅中央，具身智能收官",
    "53-memory-system": "记忆系统记住上次把钥匙放哪了：短期上下文10轮分钟级2毫秒而长期SQLite上万条永久断电不丢、情景记忆钥匙放茶几召回94%语义记忆你爱吃辣91%程序性87%、标签索引5条召回8.5毫秒准确率94%而50条拖到58毫秒降到71%、遗忘曲线不复习7天只剩50%复习后还有79%、坑检索慢全表扫120毫秒加索引到8毫秒与错误记忆低置信度加好像接受度45%到83%，问钥匙在哪答您上次放茶几了，方向三情感陪伴开篇",
    "54-proactive-reminder": "主动提醒到点了该吃药浇花遛狗：简单轮询误差0.5分钟cron定时0.02分钟加NTP校时0.01分钟秒级、时区UTC转本地否则北京8点药会16点响按时率暴跌到8%、提醒方式语音到达96%打扰6手机推送88%打扰3灯光72%打扰2、重复提醒10分钟间隔服药依从性92%最高、坑时区无NTP时钟漂移30秒每天要NTP加UTC转本地与太烦说闭嘴取消当日关掉功能比例58%降到12%，每天8点自动提醒吃药",
    "55-anomaly-detection": "异常检测漏水烟雾陌生人闯入：水位34检出0.5秒误报2%、MQ-2烟雾35检出3秒误报5%、PIR人体32检出0.3秒误报18%、异常分三级紧急烟雾漏水3秒关阀开窗远程报警重要闯入5秒拍照推送提醒门窗30秒、坑宠物误报单鉴PIR35%双鉴PIR加微波4%检出仍94%与MQ-2老化6个月灵敏度100%掉到72%要换，接线水位34MQ-2 35PIR32电磁阀33，漏水关阀烟雾开窗闯入拍照推送，情感陪伴安全篇",
    "56-battery-rescue": "低电量自救自动返航充电：满电续航120分钟三级预警30%在84分钟提示20%在96分钟返航10%在108分钟强制断负载、返航成功率20%近100%与10%只剩61%与硬撑5%仅13%、对接仅里程计偏差15cm成功率62%加红外4cm93%加视觉1.5cm98%、坑桩被移动记旧坐标44%离开时重记位置93%与触点氧化普通铜片66%充电5小时弹性铜片加清氧化97%充电1.25小时，低于10%自动找桩插上",
    "57-ota-upgrade": "OTA无线升级不用插线更新固件：串口烧录4.5分钟失败5%而OTA无线2分钟失败2%、单分区断电变砖32%双分区自动回滚变砖1%回滚成功99%、电量门槛10%变砖28%与50%降到0%才允许升、ECDSA验签把恶意固件接受率100%拦到0%耗时45毫秒、坑断电变砖双分区加回滚加电量大于50%从32%降到1%与空间不足Minimal SPIFFS分区把app从1.3MB扩到1.9MB，沙发上点一下自动升级",
    "58-logging-debug": "日志与调试出问题怎么查：五级日志DEBUG占60%生产关掉噪声降60%只留INFO以上40%、16GB SD卡全量日志7天占12.6GB生产级只占4.9GB、每条立即写86万次每天寿命1.2年而缓冲每5秒批量写1.7万次寿命8年、循环覆盖加gzip能存天数22天到90天、有日志回溯3分钟定位根因而无日志靠猜25分钟、远程MQTT与Web串口崩溃回溯，翻日志3分钟定位根因，情感陪伴自我维护篇",
    "59-privacy-security": "安全与隐私不会偷看你洗澡：本地优先全云端日均上传480MB暴露8项而全本地0MB暴露0项断网可用、隐私模式软关只停算法断电0%信任42%而MOSFET硬件断电100%信任96%、唤醒物理开关0.2秒零误唤醒本地词0.6秒2次云端1.4秒5次、录音24小时自动删不留历史、接线镜头盖舵机13红灯14休眠开关15、坑软关不彻底靠MOSFET切电源与忘退隐私模式8到22点自动退滞留38%降到4%，按休眠键所有传感器物理关闭，情感陪伴收官",
    "60-open-source": "开源发布把作品分享给全世界：仓库只有代码fork成功复现22%加README41%加BOM58%加接线图74%加许可证86%加完整文档95%、许可证MIT商用友好95传染10而GPLv3传染95而Apache2.0专利95、文档自动生成覆盖92%及时95%工时3小时每月而手写55%40%12小时、坑依赖不锁版本半年后编译成功率35%而platformio锁版本92%、坑只有中文README国际star20而英文README加中文docs达100，别人fork后直接编译烧录成功，方向四产品化开篇",
    "61-small-batch": "小批量制造从1台到10台：1688阶梯价舵机单件12元10件8块5、单台成本520元而10台均价377元PCB打样5片20元摊到每台4元、学习曲线第1台90分钟第10台52分钟、质检舵机中立位一致性校准前58%校准后96%整机一次通过52%到90%、坑舵机中立位偏差每台校准写EEPROM与扭矩不一扭力螺丝刀0.3牛米65%到94%、里程碑10台一模一样互换零件正常工作，产品化制造篇",
    "62-injection-molding": "外壳注塑从3D打印到开模具：3D打印单台95元而注塑开模1万5千、成本交叉点188台打印95对注塑95、50台注塑315元而500台降到45元只有打印一半、模具费构成模架4500型腔6000设计2000试模2500、设计要点脱模斜度1.5度良率96%壁厚2毫米良率95%、材料ABS收缩0.5%表面好而PP收缩1.6%耐弯折、坑缩水增大保压85降注射速度40从8%降到1.5%与脱模划伤抛光Ra0.8加脱模剂从72%升到98%，第一批注塑外壳严丝合缝，产品化模具篇",
    "63-crowdfunding": "众筹准备讲好故事定好价格：成本377元定价×1.2亏本毛利率负3%而×2.5保本毛利率45%零售×3达52%、早鸟1.5倍566元标准2.5倍942元、预约用户转化率40%而冷流量2%差20倍、漏斗曝光10万访问8000预约100首日购买40、回报层级早鸟30%标准50%套装15%纪念5%、坑定价低亏本成本乘2.5保本与发货延迟留30天缓冲延误45%降到8%投诉32%降到6%、上线前攒100预约，产品化众筹篇",
    "64-supply-chain": "供应链管理别让一颗螺丝卡住：安全库存等于Z乘西格玛乘根号提前期95%备25个而99.9%备46个缺货率10%降到0.1%、ABC分类A类品种10%占金额70%而C类品种70%占金额10%、单供应商停产14天而双供应商3天双源加安全库存0停产、IQC不检漏检20%而关键全检加抽检漏检2%成本0.8元、坑螺丝混用M2M3M4装配错误12%统一M3内六角降到1%与芯片断供现货停产21天签年度框架协议降到3天，产100台无缺料停产，产品化供应链篇",
    "65-product-certification": "产品认证3CCEFCC怎么办：国内3C两万八8周欧盟CE一万八6周美国FCC一万二4周全做五万八、用已认证无线模块省掉射频测试从五万八降到两万二省三万六、坑模块认证不等于整机免测侥幸直送EMC通过45%预测试整改92%、坑锂电池没UN38.3报告空运被拒有报告3天到3500元海运30天、贴CEFCC标志合法出口，产品化认证篇",
    "66-packaging-logistics": "包装与物流开箱惊艳：四层防护外箱EVA内托静电袋珍珠棉破损率32%降到1%、仪式感开箱分享率8%涨到62%、顺丰1.5天破损1.5%运费18而中通3.5天破损4.5%运费8但要算破损账、跌落测试1米简易18%完整2%、坑散装泡沫屑卡舵机28%换CNC一体EVA内托1%、坑说明书没人看阅读15%改二维码视频68%客服12次降到4次，用户收到拍照发朋友圈，产品化包装篇",
    "67-after-sales": "售后体系用户不会用怎么办：FAQ长尾20条覆盖80%问题5条只有38%、问题分流80%FAQ自助15%远程诊断5%寄修、FAQ三分钟零成本而寄修7天45块差50倍、替换件舵机故障18%备货95%常坏件90%以上、坑用户不看FAQ直接找客服65%加先看这里卡片降到22%、坑远程控制隐私投诉24%首次征得同意降到2%，80%FAQ解决15%远程诊断解决，产品化售后篇",
    "68-community-ops": "社区运营让用户帮你改进产品：用户分层潜水70%偶尔20%活跃8%核心共创2%驱动社区、每周讨论第1周12条到第7周55条达成每周50+、反馈闭环提交100%到验证关闭30%周期21天压到6天、BugBounty无奖励3个每月到分档加排行榜38个每月月成本1520元、用户作品第3月3件达成每月3+、坑社区变客服群客服占比75%分频道降到22%、坑建议太多落实率8%投票每月Top3升到62%，每周50加讨论每月3加作品，产品化社区篇",
    "69-second-gen": "二代设计从用户反馈中迭代：一代Top10投诉共1000条前5项占83%、二代改进8个Top投诉全部降80%以上合计960降到170降82%、兼容决策全盘重做25%保核心API78%只换外壳85%、成本一代520降到二代450结构件注塑替代打印、上市节奏复盘2设计4打样3试产3预热4上市1共17周、坑改动大老用户差评35%保核心API降到8%、坑配件滞销45%停产后供1年维修件降到8%，二代解决8个Top投诉成本450内，产品化迭代篇",
    "70-branding": "品牌建设从创客项目到创业公司：品牌命名通用名12%普通名35%独特名68%一周回忆率、Logo识别无20%复杂45%简洁78%、官网选型Hugo构建3秒加载0.8秒而Nextjs45秒2.1秒、每周1篇技术文官网月访问200涨到5000翻25倍、知识产权商标TM300元1个月软著300元2个月外观专利1000元5个月实用新型5000元7个月、坑商标上线才申请被抢注40%立项即申请TM降到2%、坑官网无人200每周1篇升到5000，有Logo官网商标，产品化品牌篇收官",
    "71-ros2-migration": "ROS2迁移从裸机到专业框架：迁移三阶段12周迁42功能混合过渡先迁非实时、通信方式Topic2毫秒Parameter3毫秒Service6毫秒Action12毫秒按场景选、microROS延迟电机PID裸机1毫秒microROS8毫秒全ROS2PC15毫秒差15倍关键回路留ESP32、colcon增量构建120秒降到8秒15倍、学习曲线第1周15%到第12周96%从topic收发开始、坑关键回路上ROS2抖动34%留ESP32降到3%、坑学习路径错误硬啃框架达成28%从topic开始91%，功能全迁ROS2RViz可视化，进阶硬件框架篇",
    "72-moveit2": "MoveIt2专业机械臂运动规划：规划成功率默认attempts3仅42%提到attempts20放宽限速94%、运动学求解器KDL78%耗时12毫秒换TRACIK成功率97%耗时4毫秒、PlanningScene碰撞检测事故率24%降到1.5%、笛卡尔直线插补偏差18毫米降到2毫米姿态稳定96%、路径时间参数化路点220降到95执行14秒降到9秒、坑URDF关节轴向错手写正确率45%用SW2URDF插件导出98%、坑规划失败默认42%放宽attempts和限速94%，无碰撞路径平滑到达，进阶硬件机械臂篇",
    "73-nav2-advanced": "Nav2高级导航动态避障与重规划：VoxelGrid动态层避障成功率22%升到91%响应120毫秒、重规划5Hz成功率92%CPU45%性价比最高10HzCPU飙78%、行为树BT恢复等待绕行重定位任务完成率58%升到94%、多楼层2D激光切层46%加楼层信标96%、坑膨胀半径固定全局035米门框通过率18%按场景动态调95%、坑重规划震荡无冷却抖动28次加冷却2秒降到3次，人走过停下等人过再走，进阶硬件导航篇",
    "81-rtos-realtime": "机器人操作系统进阶：多进程与实时性，三任务拆分、三种 IPC 与双核调度把电机 100Hz 抖动压到 0.16ms",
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
