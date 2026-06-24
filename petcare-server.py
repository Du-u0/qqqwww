"""
毛孩守护站 - 后端搜索服务
实时搜索 DuckDuckGo + 智能聚合回答
"""
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from duckduckgo_search import DDGS
from baidusearch.baidusearch import search as baidu_search
import re
import json
import os

app = Flask(__name__, static_folder=None)
# 显式配置 CORS，允许所有来源（开发环境）
CORS(app, origins='*', supports_credentials=False)

# HTML 文件所在目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 本地知识库作为兜底（之前搜索好的权威信息）
LOCAL_KB = {
    "金毛": {
        "喂养": "金毛犬科学喂养：幼犬每日3-4餐（50-80g/餐），成犬每日2餐（600-900g/天）。蛋白质22%-26%，需补葡萄糖胺护关节。禁忌：巧克力、葡萄、洋葱、大蒜。",
        "健康": "金毛常见疾病：髋关节发育不良（~20%发病率）、皮肤病、甲状腺功能减退、癌症（60%死于癌症）。每年体检+关节营养+体重控制是预防核心。",
        "疫苗": "金毛疫苗：6-8周首针→10-12周二针→14-16周三针+狂犬。此后每年加强。驱虫：幼犬每月体内驱虫，成犬每3个月。体外驱虫每月。"
    },
    "猫": {
        "喂养": "猫咪科学喂养：成猫每日2餐，粗蛋白≥30%，必须含牛磺酸。禁忌：巧克力、洋葱、葡萄（急性肾衰竭）、百合花（剧毒）、生牛奶。",
        "健康": "猫咪常见病：泌尿系统疾病（约10%发病率）、慢性肾病（7岁以上~30%）、猫瘟（幼猫致死率90%）。充足饮水+定期体检是预防关键。",
        "疫苗": "猫疫苗：8-9周首针猫三联→12-13周二针→16周三针+狂犬。此后每年加强。驱虫：幼猫每月体内外驱虫，成猫每3月体内+每月体外。"
    },
    "鹦鹉": {
        "喂养": "鹦鹉喂养：滋养丸50%+种子粮40%+蔬果10%。墨鱼骨全年供应补钙。禁忌：牛油果（剧毒）、巧克力、咖啡因、洋葱、大蒜、苹果籽。",
        "健康": "鹦鹉常见病：呼吸道感染（感冒/鹦鹉热）、消化道疾病（拉稀/嗉囊炎）、营养缺乏症（维A/钙）。羽毛状态是健康晴雨表。",
        "疫苗": "鹦鹉无标准疫苗。预防靠：营养均衡+笼舍清洁+新鸟隔离14天+每年体检。保健砂+墨鱼骨常年供应。"
    }
}

def detect_pet_type(question):
    """检测提问涉及哪种宠物"""
    q = question.lower()
    if any(w in q for w in ['金毛', '狗', '犬', '泰迪', '柯基', '哈士奇', '拉布拉多', '贵宾']):
        return '金毛'
    if any(w in q for w in ['猫', '咪', '英短', '美短', '布偶', '暹罗', '橘猫', '狸花']):
        return '猫'
    if any(w in q for w in ['鹦鹉', '虎皮', '玄凤', '牡丹', '金刚', '鸟']):
        return '鹦鹉'
    return None

def detect_topic(question):
    """检测问题主题"""
    q = question
    if any(w in q for w in ['吃', '喂', '食', '粮', '营养', '食物', '伙食', '餐', '罐头', '干粮', '湿粮']):
        return '喂养'
    if any(w in q for w in ['病', '健康', '生病', '症状', '疫苗', '驱虫', '预防', '体检', '医院']):
        return '健康'
    if any(w in q for w in ['疫苗', '打针', '免疫']):
        return '疫苗'
    return None

def search_duckduckgo(question, max_results=5):
    """DuckDuckGo 搜索（需科学上网）"""
    try:
        with DDGS() as ddgs:
            search_query = f"{question} 宠物 养护 科学喂养"
            results = list(ddgs.text(search_query, max_results=max_results))
            if not results:
                return None
            return format_results(question, results, "DuckDuckGo")
    except Exception as e:
        print(f"[WARN] DuckDuckGo 搜索失败: {e}")
        return None

def search_baidu(question, max_results=5):
    """百度搜索（国内可用）"""
    try:
        search_query = f"{question} 宠物 养护"
        results = baidu_search(search_query, num_results=max_results)
        if not results:
            return None
        return format_results(question, results, "百度")
    except Exception as e:
        print(f"[WARN] 百度搜索失败: {e}")
        return None

def format_results(question, results, engine_name):
    """聚合搜索结果"""
    answer_parts = [f"🌐 以下是根据全网搜索「{question}」的结果（来源：{engine_name}）：\n"]
    
    for i, r in enumerate(results[:5], 1):
        title = r.get('title', '') or r.get('name', '无标题')
        body = (r.get('body', '') or r.get('abstract', '') or r.get('snippet', '')).strip()
        href = r.get('href', '') or r.get('url', '')
        if body:
            snippet = body[:200] + ('...' if len(body) > 200 else '')
            answer_parts.append(f"📌 {title}\n{snippet}\n")
    
    answer_parts.append("\n💡 搜索结果来自网络，具体养护方案请结合兽医建议。")
    return '\n'.join(answer_parts)

def search_web(question, max_results=5, timeout=8):
    """双重搜索引擎：先百度（国内快），再 DuckDuckGo（国际），带超时"""
    import concurrent.futures
    
    # 用线程池执行搜索，设置超时
    with concurrent.futures.ThreadPoolExecutor() as executor:
        # 先试百度
        future = executor.submit(search_baidu, question, max_results)
        try:
            result = future.result(timeout=timeout)
            if result:
                print("[OK] 百度搜索成功")
                return result
        except concurrent.futures.TimeoutError:
            print(f"[WARN] 百度搜索超时({timeout}s)")
        except Exception as e:
            print(f"[WARN] 百度搜索失败: {e}")
    
    with concurrent.futures.ThreadPoolExecutor() as executor:
        # 再试 DuckDuckGo
        future = executor.submit(search_duckduckgo, question, max_results)
        try:
            result = future.result(timeout=timeout)
            if result:
                print("[OK] DuckDuckGo 搜索成功")
                return result
        except concurrent.futures.TimeoutError:
            print(f"[WARN] DuckDuckGo 搜索超时({timeout}s)")
        except Exception as e:
            print(f"[WARN] DuckDuckGo 搜索失败: {e}")
    
    print("[WARN] 两个搜索引擎均失败或超时，使用本地知识库")
    return None

def get_local_answer(question):
    """用本地知识库兜底"""
    pet = detect_pet_type(question)
    topic = detect_topic(question)
    
    if pet and topic and pet in LOCAL_KB and topic in LOCAL_KB[pet]:
        return f"📚 本地知识库回答（关于{pet}的{topic}问题）：\n\n{LOCAL_KB[pet][topic]}"
    
    # 泛化回答
    return f"📚 本地知识库回答：\n\n关于「{question}」，建议从以下几点关注：\n• 了解宠物品种特性和年龄阶段\n• 选择优质主食，定时定量\n• 保证充足清洁饮水\n• 按时接种疫苗，定期驱虫\n• 出现异常及时就医\n\n💡 你可以告诉我具体的宠物品种，我能给出更精准的建议。"

@app.route('/api/ask', methods=['POST', 'OPTIONS'])
def ask():
    """接收前端提问，返回搜索+聚合后的回答"""
    # 手动加 CORS 头，双保险
    if request.method == 'OPTIONS':
        resp = jsonify({})
        resp.headers['Access-Control-Allow-Origin'] = '*'
        resp.headers['Access-Control-Allow-Methods'] = 'POST, OPTIONS'
        resp.headers['Access-Control-Allow-Headers'] = 'Content-Type'
        return resp, 200

    data = request.get_json()
    if not data:
        return jsonify({"error": "请求数据为空"}), 400
    
    question = data.get('question', '').strip()
    if not question:
        return jsonify({"error": "问题不能为空"}), 400
    
    print(f"\n[PetCare] 收到提问: {question}")
    
    # 1. 先尝试联网搜索（带超时，最多等8秒）
    print("[INFO] 正在尝试联网搜索...")
    web_answer = search_web(question, max_results=5, timeout=8)
    
    if web_answer:
        print("[OK] 联网搜索成功，返回搜索结果")
        return jsonify({
            "answer": web_answer,
            "source": "web_search",
            "status": "success"
        })
    
    # 2. 搜索失败，降级到本地知识库
    print("[WARN] 联网搜索失败，使用本地知识库兜底")
    local_answer = get_local_answer(question)
    return jsonify({
        "answer": local_answer,
        "source": "local_kb",
        "status": "success"
    })

@app.route('/')
def index():
    """托管前端页面"""
    return send_from_directory(BASE_DIR, 'pet-care-site.html')

@app.route('/api/health', methods=['GET'])
def health():
    """健康检查"""
    return jsonify({"status": "ok", "service": "毛孩守护站搜索服务"})

if __name__ == '__main__':
    import sys, os
    sys.stdout.reconfigure(encoding='utf-8')
    port = int(os.environ.get('PORT', 5555))
    print("=" * 50)
    print(f"[PetCare] 毛孩守护站启动中... (端口: {port})")
    print("=" * 50)
    app.run(host='0.0.0.0', port=port, debug=False)
