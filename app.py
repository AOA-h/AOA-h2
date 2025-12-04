from flask import Flask, render_template, request, jsonify, redirect, url_for, Response
from flask_socketio import SocketIO, emit, join_room, leave_room
import json
import os
import bcrypt
import datetime
import time
import requests
from sseclient import SSEClient
import re

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'
socketio = SocketIO(app)

# 用户和房间数据
users = {}  # 在线用户
rooms = {}
default_room = 'main_room'

# 用户数据文件路径
USERS_DATA_FILE = 'users.json'

# 加载用户数据
def load_users_data():
    """从JSON文件加载用户数据"""
    if os.path.exists(USERS_DATA_FILE):
        with open(USERS_DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}

# 保存用户数据
def save_users_data(users_data):
    """将用户数据保存到JSON文件"""
    with open(USERS_DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(users_data, f, ensure_ascii=False, indent=2)

# 初始化用户数据
users_data = load_users_data()

# 加载配置文件
def load_config():
    config_path = os.path.join(os.path.dirname(__file__), 'config.json')
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        # 如果配置文件不存在，返回默认配置
        return {
            "servers": [
                {
                    "name": "本地服务器",
                    "url": "http://127.0.0.1:5000"
                }
            ]
        }

config = load_config()

@app.route('/')
def index():
    return render_template('login.html', servers=config['servers'])

@app.route('/register', methods=['GET', 'POST'])
def register():
    """用户注册页面"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # 检查用户名是否已存在
        if username in users_data:
            return render_template('register.html', error='用户名已存在', servers=config['servers'])
        
        # 检查密码长度
        if len(password) < 6:
            return render_template('register.html', error='密码长度不能少于6位', servers=config['servers'])
        
        # 密码哈希
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
        
        # 添加新用户
        users_data[username] = {
            'password': hashed_password,
            'register_time': str(datetime.datetime.now())
        }
        
        # 保存用户数据
        save_users_data(users_data)
        
        # 注册成功后跳转到登录页面
        return redirect(url_for('index', message='注册成功，请登录'))
    
    return render_template('register.html', servers=config['servers'])

@app.route('/chat', methods=['POST'])
def chat():
    """用户登录处理"""
    username = request.form.get('username')
    password = request.form.get('password')
    
    # 检查用户名是否存在
    if username not in users_data:
        return redirect(url_for('index', error='用户名不存在'))
    
    # 检查密码是否正确
    if not bcrypt.checkpw(password.encode('utf-8'), users_data[username]['password'].encode('utf-8')):
        return redirect(url_for('index', error='密码错误'))
    
    # 检查用户是否已在线
    if username in users:
        return redirect(url_for('index', error='用户已在线'))
    
    return render_template('chat.html', nickname=username)

@app.route('/config')
def get_config():
    # 每次请求时重新加载配置文件，确保获取最新数据
    return jsonify(load_config())

@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    sid = request.sid
    nickname = None
    
    # 查找并移除用户
    for user_nick, user_sid in users.items():
        if user_sid == sid:
            nickname = user_nick
            break
    
    if nickname:
        del users[nickname]
        # 广播用户离开消息
        emit('user_left', {'nickname': nickname, 'users': list(users.keys())}, room=default_room, broadcast=True)
        print(f'User {nickname} disconnected (下线)')

@socketio.on('join')
def handle_join(data):
    nickname = data['nickname']
    sid = request.sid
    
    # 存储用户信息
    users[nickname] = sid
    
    # 加入房间
    join_room(default_room)
    
    # 广播新用户加入消息
    emit('user_joined', {'nickname': nickname, 'users': list(users.keys())}, room=default_room, broadcast=True)
    print(f'User {nickname} joined')

@socketio.on('send_message')
def handle_message(data):
    nickname = data['nickname']
    message = data['message']
    timestamp = data['timestamp']
    
    # 处理特殊指令
    response_data = {
        'nickname': nickname,
        'message': message,
        'timestamp': timestamp,
        'type': 'normal'
    }
    
    # 检查是否为@命令
    if message.startswith('@'):
        parts = message.split(' ', 1)
        if len(parts) >= 1:
            command = parts[0].lower()
            
            if command == '@电影' and len(parts) > 1:
                # 电影播放指令，使用解析URL
                url = parts[1].strip()
                # 验证URL格式，确保包含协议
                import re
                
                # 如果URL不包含协议，尝试添加https协议
                if not url.startswith(('http://', 'https://')):
                    url = 'https://' + url
                
                # 使用jx.m3u8.tv解析URL
                parsed_url = f"https://jx.m3u8.tv/jiexi/?url={url}"
                
                response_data['type'] = 'movie'
                response_data['url'] = parsed_url
            elif command == '@郝罗' and len(parts) > 1:
                    # AI对话指令，对接SiliconFlow API
                    query = parts[1].strip()
                    response_data['type'] = 'ai'
                    
                    # 先发送AI正在思考中的消息
                    response_data['ai_response'] = '@郝罗' + query + '\nAI 正在思考中..(模拟)'
                    emit('receive_message', response_data, room=default_room, broadcast=True)
                    
                    # 调用SiliconFlow API获取AI回复
                    try:
                        ai_response = call_siliconflow_api(query)
                        response_data['ai_response'] = ai_response
                    except Exception as e:
                        response_data['ai_response'] = f'抱歉，AI服务暂时不可用：{str(e)}'
                    
                    # 发送最终AI回复
                    emit('receive_message', response_data, room=default_room, broadcast=True)
                    return  # 防止后续的默认发送
            elif command == '@天气':
                # 天气查询指令
                city = parts[1].strip() if len(parts) > 1 else '北京'  # 默认城市为北京
                response_data['type'] = 'weather'
                response_data['city'] = city
                
                # 先发送正在获取天气的消息
                response_data['weather_status'] = 'loading'
                response_data['weather_data'] = None
                emit('receive_message', response_data, room=default_room, broadcast=True)
                
                # 调用天气API获取天气数据
                try:
                    weather_data = get_weather_data(city)
                    response_data['weather_status'] = 'success'
                    response_data['weather_data'] = weather_data
                except Exception as e:
                    response_data['weather_status'] = 'error'
                    response_data['error_message'] = f'获取天气失败：{str(e)}'
                
                # 发送最终天气回复
                emit('receive_message', response_data, room=default_room, broadcast=True)
                return  # 防止后续的默认发送
            elif command == '@新闻':
                # 新闻查询指令，支持关键词搜索
                response_data['type'] = 'news'
                
                # 先发送正在获取新闻的消息
                response_data['news_status'] = 'loading'
                emit('receive_message', response_data, room=default_room, broadcast=True)
                
                # 调用新闻API获取新闻数据
                try:
                    # 提取关键词
                    keyword = message[3:].strip() if len(message) > 3 else None
                    news_data = get_news_data(keyword)
                    response_data['news_status'] = 'success'
                    response_data['news_data'] = news_data
                except Exception as e:
                    response_data['news_status'] = 'error'
                    response_data['error_message'] = f'获取新闻失败：{str(e)}'
                
                # 发送最终新闻回复
                emit('receive_message', response_data, room=default_room, broadcast=True)
                return  # 防止后续的默认发送
            elif command == '@音乐':
                # 音乐查询指令
                song_name = parts[1].strip() if len(parts) > 1 else '默认歌曲'  # 默认歌曲
                response_data['type'] = 'music'
                response_data['song_name'] = song_name
                
                # 先发送正在搜索音乐的消息
                response_data['music_status'] = 'loading'
                emit('receive_message', response_data, room=default_room, broadcast=True)
                
                # 调用音乐API获取音乐数据
                try:
                    music_data = get_music_data(song_name)
                    response_data['music_status'] = 'success'
                    response_data['music_data'] = music_data
                except Exception as e:
                    response_data['music_status'] = 'error'
                    response_data['error_message'] = f'搜索音乐失败：{str(e)}'
                
                # 发送最终音乐回复
                emit('receive_message', response_data, room=default_room, broadcast=True)
                return  # 防止后续的默认发送
            elif command == '@天气':
                # 天气查询指令
                city_name = parts[1].strip() if len(parts) > 1 else '北京'  # 默认北京
                response_data['type'] = 'weather'
                response_data['city_name'] = city_name
                
                # 先发送正在获取天气的消息
                response_data['weather_status'] = 'loading'
                emit('receive_message', response_data, room=default_room, broadcast=True)
                
                # 调用天气API获取天气数据
                try:
                    weather_data = get_weather_data(city_name)
                    response_data['weather_status'] = 'success'
                    response_data['weather_data'] = weather_data
                except Exception as e:
                    response_data['weather_status'] = 'error'
                    response_data['error_message'] = f'获取天气失败：{str(e)}'
                
                # 发送最终天气回复
                emit('receive_message', response_data, room=default_room, broadcast=True)
                return  # 防止后续的默认发送
    
    # 发送消息到房间
    emit('receive_message', response_data, room=default_room, broadcast=True)

def call_siliconflow_api(query):
    """调用SiliconFlow API获取AI回复，如果失败则返回增强的模拟响应"""
    url = "https://api.siliconflow.cn/v1/chat/completions"
    
    payload = {
        "model": "Qwen/Qwen2.5-7B-Instruct",
        "messages": [
            {
                "role": "system",
                "content": "你是一个智能AI助手郝罗，负责回答用户的问题。"
            },
            {
                "role": "user",
                "content": query
            }
        ],
        "stream": True  # 启用流式响应
    }
    
    headers = {
        "Authorization": "Bearer sk-ppttgrmtitgbnpbigqxkykzwugluuokslsactjpxljxbewz",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.post(url, json=payload, headers=headers, stream=True)
        response.raise_for_status()
        
        # 使用SSEClient处理流式响应
        client = SSEClient(response)
        full_response = ""
        
        for event in client.events():
            if event.data.strip() != '[DONE]':
                try:
                    data = json.loads(event.data)
                    if 'choices' in data and data['choices'] and 'message' in data['choices'][0]:
                        delta = data['choices'][0]['message'].get('content', '')
                        full_response += delta
                except json.JSONDecodeError:
                    continue
        
        # 确保返回的响应不为空
        return full_response if full_response else "我收到了你的问题，但没有获得具体回答。请尝试其他问题。"
    except Exception as e:
        # 当API调用失败时，返回增强的模拟响应
        query_lower = query.lower()
        
        # 问候语回复
        if any(keyword in query_lower for keyword in ['你好', '嗨', 'hello', 'hi']):
            greetings = [
                "你好！我是AI助手郝罗，很高兴见到你！有什么可以帮助你的吗？",
                "嗨！我是郝罗，你的AI助手。今天过得怎么样？需要我为你做些什么？",
                "你好呀！我是郝罗，随时准备为你提供帮助。请告诉我你想了解什么。"
            ]
            return greetings[hash(query) % len(greetings)]
        
        # 感谢回复
        elif any(keyword in query_lower for keyword in ['谢谢', '感谢', 'thanks', 'thank you']):
            thanks = [
                "不客气！能帮到你我很开心。",
                "不用谢！有什么需要随时告诉我。",
                "非常乐意帮到你！期待再次为你服务。"
            ]
            return thanks[hash(query) % len(thanks)]
        
        # 自我介绍类问题
        elif any(keyword in query_lower for keyword in ['你是谁', '介绍自己', 'what are you', 'who are you']):
            return "我是郝罗，一个智能AI助手。我可以回答你的问题，提供各种信息，还可以帮助你解决一些简单的问题。虽然我现在使用的是模拟模式，但我会尽力为你提供最好的帮助！"
        
        # 能力相关问题
        elif any(keyword in query_lower for keyword in ['能做什么', '功能', '能力', 'capabilities']):
            return "我可以回答各种问题，提供信息，进行简单的对话交流。在这个聊天室中，你可以通过@郝罗+问题的方式随时向我提问。虽然我现在使用的是模拟模式，但我会尽力为你提供有用的回答！"
        
        # 天气相关问题
        elif any(keyword in query_lower for keyword in ['天气', '温度', '晴', '雨', 'snow', 'weather']):
            return "你可以使用@天气 城市名 来获取天气信息，例如：@天气 北京"
        
        # 时间相关问题
        elif any(keyword in query_lower for keyword in ['时间', '几点', 'date', 'time']):
            current_time = time.strftime("%Y年%m月%d日 %H:%M:%S", time.localtime())
            return f"当前时间是：{current_time}"
        
        # 问题类回复（包含什么、如何、为什么等疑问词）
        elif any(keyword in query_lower for keyword in ['什么', '如何', '怎么', '为什么', 'why', 'how', 'what', '？', '?']):
            questions = [
                "这是个很好的问题！让我想想...根据我的了解，这个问题涉及到多个方面，需要从不同角度来考虑。",
                "关于这个问题，我认为有几个关键点值得注意。首先...虽然我无法给出完整答案，但希望这些信息对你有帮助！",
                "你提出了一个有趣的问题。虽然我现在只能提供有限的信息，但我建议你可以从这些方面思考..."
            ]
            return questions[hash(query) % len(questions)]
        
        # 其他一般性回复
        else:
            general_responses = [
                f"关于'{query}'，我理解你的需求。虽然我当前使用的是模拟模式，但我会尽力提供帮助。你可以尝试提供更多细节，让我更好地理解你的问题。",
                f"你提到了'{query}'，这是一个很有意思的话题！我很乐意和你讨论这个问题。",
                f"感谢你分享'{query}'。虽然我现在只能提供基本的回应，但我在认真聆听你的每一个问题。"
            ]
            return general_responses[hash(query) % len(general_responses)]


def get_weather_data(city):
    """获取天气数据（模拟）"""
    # 模拟天气数据
    weather_conditions = ['晴', '多云', '阴', '小雨', '中雨', '雷阵雨']
    condition = weather_conditions[hash(city) % len(weather_conditions)]
    
    # 根据天气条件生成温度（模拟）
    if condition in ['晴']:
        temperature = 25 + (hash(city) % 10)
    elif condition in ['多云', '阴']:
        temperature = 20 + (hash(city) % 8)
    else:
        temperature = 15 + (hash(city) % 10)
    
    # 生成空气质量（模拟）
    air_quality_levels = ['优', '良', '轻度污染', '中度污染']
    air_quality = air_quality_levels[hash(city) % len(air_quality_levels)]
    
    # 生成风力（模拟）
    wind_speed = 1 + (hash(city) % 5)
    
    # 生成未来几天的天气预报（模拟）
    forecast_days = ['周四', '周五', '周六', '周日', '周一', '周二']
    forecast = []
    for day in forecast_days:
        day_condition = weather_conditions[hash(city + day) % len(weather_conditions)]
        day_temp = 15 + (hash(city + day) % 15)
        forecast.append({
            'day': day,
            'condition': day_condition,
            'temperature': day_temp
        })
    
    return {
        'city': city,
        'condition': condition,
        'temperature': temperature,
        'air_quality': air_quality,
        'wind_speed': wind_speed,
        'forecast': forecast
    }


def get_news_data(keyword=None):
    """获取新闻数据（模拟），支持关键词搜索"""
    # 模拟新闻数据
    news_items = [
        {
            'title': '科技巨头发布全新AI模型，性能提升30%',
            'content': '今日，某科技巨头宣布发布全新一代AI模型，该模型在多项基准测试中性能提升了30%，预计将广泛应用于各个领域。',
            'source': '科技日报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '全球气候变化会议达成重要协议',
            'content': '为期两周的全球气候变化会议在昨日落下帷幕，各国代表达成了多项重要协议，共同应对气候变化挑战。',
            'source': '国际新闻',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '新能源汽车销量再创新高',
            'content': '最新数据显示，今年第三季度新能源汽车销量同比增长超过50%，市场渗透率持续提升。',
            'source': '财经时报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '医学研究取得重大突破，新型药物进入临床试验',
            'content': '某著名医学研究机构宣布在癌症治疗领域取得重大突破，一种新型药物已进入临床试验阶段。',
            'source': '健康时报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '人工智能在医疗领域的应用前景广阔',
            'content': '人工智能技术正在医疗领域发挥越来越重要的作用，包括疾病诊断、药物研发和患者护理等方面。',
            'source': '科技日报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '中国航天事业取得新进展',
            'content': '我国最新发射的卫星成功进入预定轨道，标志着我国航天事业在深空探测领域取得了新的突破。',
            'source': '人民日报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '全球经济复苏迹象明显',
            'content': '最新的经济数据显示，全球主要经济体的经济活动正在逐步恢复，市场信心有所增强。',
            'source': '财经时报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '新型冠状病毒疫苗研发进展顺利',
            'content': '多国科学家团队宣布，他们研发的新型冠状病毒疫苗在临床试验中取得了积极的结果。',
            'source': '健康时报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '教育数字化转型加速推进',
            'content': '随着互联网技术的发展，教育数字化转型正在加速推进，在线教育市场规模不断扩大。',
            'source': '教育时报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        },
        {
            'title': '环境保护成为全球共识',
            'content': '越来越多的国家和地区开始重视环境保护问题，采取了一系列措施减少碳排放和保护环境。',
            'source': '环境报',
            'date': time.strftime("%Y年%m月%d日", time.localtime())
        }
    ]
    
    # 如果有关键词，进行搜索
    if keyword:
        keyword_lower = keyword.lower()
        filtered_items = []
        for item in news_items:
            if keyword_lower in item['title'].lower() or keyword_lower in item['content'].lower():
                filtered_items.append(item)
        # 如果没有找到匹配的新闻，返回所有新闻
        news_items = filtered_items if filtered_items else news_items
    
    return {
        'date': time.strftime("%Y年%m月%d日", time.localtime()),
        'content': f'关键词搜索: {keyword}' if keyword else '每天60秒，看懂世界。',
        'news_items': news_items
    }


def get_weather_data(city_name):
    """获取天气数据（模拟）"""
    # 模拟天气条件列表
    weather_conditions = ['晴', '多云', '阴', '小雨', '中雨', '雷阵雨']
    air_qualities = ['优', '良', '轻度污染', '中度污染']
    wind_speeds = ['1级', '2级', '3级', '4级', '5级']
    
    # 根据城市名生成模拟数据
    city_hash = hash(city_name)
    current_condition = weather_conditions[city_hash % len(weather_conditions)]
    air_quality = air_qualities[city_hash % len(air_qualities)]
    wind_speed = wind_speeds[city_hash % len(wind_speeds)]
    
    # 生成当前温度（15-35度之间）
    current_temp = 15 + (city_hash % 21)
    
    # 生成未来3天的天气预报
    forecast = []
    import datetime
    today = datetime.datetime.now()
    for i in range(1, 4):
        day = (today + datetime.timedelta(days=i)).strftime('%m/%d')
        condition = weather_conditions[(city_hash + i) % len(weather_conditions)]
        temp = 15 + ((city_hash + i) % 21)
        forecast.append({
            'day': day,
            'condition': condition,
            'temperature': temp
        })
    
    # 模拟天气数据
    weather_data = {
        'city': city_name,
        'temperature': current_temp,
        'condition': current_condition,
        'air_quality': air_quality,
        'wind_speed': wind_speed,
        'forecast': forecast
    }
    
    return weather_data

def get_music_data(song_name):
    """获取音乐数据（模拟）"""
    # 使用真实的免费音频样本URL
    sample_mp3_urls = [
        'https://www.soundhelix.com/examples/mp3/SoundHelix-Song-1.mp3',
        'https://www.soundhelix.com/examples/mp3/SoundHelix-Song-2.mp3',
        'https://www.soundhelix.com/examples/mp3/SoundHelix-Song-3.mp3'
    ]
    
    # 根据歌曲名选择不同的样本URL
    url_index = hash(song_name) % len(sample_mp3_urls)
    
    # 模拟音乐数据
    music_data = {
        'song_name': song_name,
        'artist': '未知艺术家',
        'album': '未知专辑',
        'duration': '03:45',
        'play_url': sample_mp3_urls[url_index],  # 真实的音频样本URL
        'cover_url': 'https://via.placeholder.com/150'  # 模拟封面URL
    }
    
    return music_data


if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)