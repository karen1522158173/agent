import flask
from flask import Flask, render_template_string, jsonify, request
import requests
import datetime
import logging

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)

# ---------- 汇率API服务 ----------
EXCHANGE_API_URL = 'https://api.frankfurter.app/latest'

def fetch_exchange_rate() -> dict:
    """
    从外部API获取CNY/USD汇率
    返回: {'rate_cny_usd': float, 'rate_usd_cny': float, 'date': str, 'error': str or None}
    """
    try:
        response = requests.get(EXCHANGE_API_URL, params={'from': 'CNY', 'to': 'USD'}, timeout=10)
        if response.status_code != 200:
            return {'error': '汇率数据获取失败，请稍后重试'}
        data = response.json()
        rate_cny_usd = data['rates']['USD']
        rate_usd_cny = 1.0 / rate_cny_usd if rate_cny_usd != 0 else 0
        date = data['date']
        return {
            'rate_cny_usd': round(rate_cny_usd, 6),
            'rate_usd_cny': round(rate_usd_cny, 6),
            'date': date,
            'error': None
        }
    except requests.exceptions.RequestException as e:
        logging.error(f'请求汇率API失败: {e}')
        return {'error': '网络连接失败，请检查网络后重试'}
    except (KeyError, TypeError, ValueError) as e:
        logging.error(f'解析汇率数据失败: {e}')
        return {'error': '汇率数据异常，请稍后重试'}

# ---------- 路由 ----------
@app.route('/')
def index():
    """渲染主页"""
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/rate')
def get_rate():
    """返回CNY/USD汇率JSON"""
    result = fetch_exchange_rate()
    if result['error']:
        return jsonify({'success': False, 'error': result['error']}), 503
    return jsonify({
        'success': True,
        'rate_cny_usd': result['rate_cny_usd'],
        'rate_usd_cny': result['rate_usd_cny'],
        'update_time': result['date']
    })

# ---------- HTML模板 ----------
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>人民币兑换美元汇率</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
            background-color: #f0f4f8;
            color: #1a202c;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            padding: 20px;
        }
        .container {
            max-width: 480px;
            width: 100%;
            background: #ffffff;
            border-radius: 16px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.1);
            padding: 30px 24px;
        }
        h1 {
            font-size: 1.6rem;
            text-align: center;
            margin-bottom: 8px;
            color: #2d3748;
        }
        .subtitle {
            text-align: center;
            color: #718096;
            font-size: 0.9rem;
            margin-bottom: 24px;
        }
        .status-bar {
            min-height: 24px;
            text-align: center;
            margin-bottom: 12px;
            font-size: 0.9rem;
        }
        .error-msg {
            color: #e53e3e;
            background: #fff5f5;
            padding: 8px 12px;
            border-radius: 8px;
            display: inline-block;
        }
        .loading {
            color: #3182ce;
        }
        .rate-cards {
            display: flex;
            gap: 12px;
            margin-bottom: 20px;
        }
        .rate-card {
            flex: 1;
            background: #f7fafc;
            border: 1px solid #e2e8f0;
            border-radius: 10px;
            padding: 14px;
            text-align: center;
        }
        .rate-card .label {
            font-size: 0.8rem;
            color: #718096;
            margin-bottom: 4px;
        }
        .rate-card .value {
            font-size: 1.2rem;
            font-weight: 600;
            color: #2b6cb0;
        }
        .update-time {
            text-align: center;
            font-size: 0.75rem;
            color: #a0aec0;
            margin-bottom: 20px;
        }
        .converter-section {
            margin-bottom: 18px;
        }
        .converter-label {
            font-weight: 600;
            margin-bottom: 6px;
            color: #4a5568;
        }
        .input-group {
            display: flex;
            align-items: center;
            gap: 8px;
            margin-bottom: 6px;
        }
        .input-group input {
            flex: 1;
            padding: 10px 12px;
            border: 1px solid #cbd5e0;
            border-radius: 8px;
            font-size: 1rem;
            transition: border-color 0.2s;
            outline: none;
        }
        .input-group input:focus {
            border-color: #3182ce;
            box-shadow: 0 0 0 2px rgba(49,130,206,0.2);
        }
        .input-group span {
            font-size: 0.95rem;
            color: #4a5568;
            min-width: 40px;
        }
        .conversion-result {
            font-size: 0.95rem;
            color: #2d3748;
            background: #ebf8ff;
            padding: 8px 12px;
            border-radius: 8px;
            margin-top: 4px;
            min-height: 38px;
            line-height: 1.5;
        }
        .input-error {
            color: #c53030;
            font-size: 0.85rem;
            margin-top: 4px;
            min-height: 20px;
        }
        .refresh-btn {
            width: 100%;
            padding: 12px;
            background-color: #2b6cb0;
            color: white;
            border: none;
            border-radius: 10px;
            font-size: 1rem;
            font-weight: 600;
            cursor: pointer;
            transition: background-color 0.2s, opacity 0.2s;
            margin-top: 8px;
        }
        .refresh-btn:hover:not(:disabled) {
            background-color: #2c5282;
        }
        .refresh-btn:disabled {
            background-color: #a0aec0;
            cursor: not-allowed;
        }
        @media (max-width: 480px) {
            .container {
                padding: 20px 16px;
            }
            .rate-cards {
                flex-direction: column;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>💱 人民币兑美元汇率</h1>
        <p class="subtitle">实时查询与双向换算</p>
        
        <!-- 状态提示区域 -->
        <div class="status-bar" id="statusBar">
            <span class="loading" id="loadingMsg">正在加载汇率数据...</span>
        </div>
        
        <!-- 汇率卡片 -->
        <div class="rate-cards">
            <div class="rate-card">
                <div class="label">1 CNY =</div>
                <div class="value" id="rateCnyUsd">--</div>
                <div class="label">USD</div>
            </div>
            <div class="rate-card">
                <div class="label">1 USD =</div>
                <div class="value" id="rateUsdCny">--</div>
                <div class="label">CNY</div>
            </div>
        </div>
        
        <!-- 最后更新时间 -->
        <div class="update-time" id="updateTime">最后更新：--</div>
        
        <!-- 人民币转美元 -->
        <div class="converter-section">
            <div class="converter-label">🇨🇳 人民币 → 美元</div>
            <div class="input-group">
                <input type="number" id="cnyInput" placeholder="输入人民币金额" step="any" min="0" autocomplete="off">
                <span>CNY</span>
            </div>
            <div class="input-error" id="cnyError"></div>
            <div class="conversion-result" id="cnyResult">请输入金额进行换算</div>
        </div>
        
        <!-- 美元转人民币 -->
        <div class="converter-section">
            <div class="converter-label">🇺🇸 美元 → 人民币</div>
            <div class="input-group">
                <input type="number" id="usdInput" placeholder="输入美元金额" step="any" min="0" autocomplete="off">
                <span>USD</span>
            </div>
            <div class="input-error" id="usdError"></div>
            <div class="conversion-result" id="usdResult">请输入金额进行换算</div>
        </div>
        
        <!-- 刷新按钮 -->
        <button class="refresh-btn" id="refreshBtn" onclick="refreshRate()">刷新汇率</button>
    </div>

    <script>
        // ---------- 状态变量 ----------
        let rateCnyUsd = null;
        let rateUsdCny = null;
        let isRefreshing = false;

        // DOM元素
        const statusBar = document.getElementById('statusBar');
        const loadingMsg = document.getElementById('loadingMsg');
        const rateCnyUsdEl = document.getElementById('rateCnyUsd');
        const rateUsdCnyEl = document.getElementById('rateUsdCny');
        const updateTimeEl = document.getElementById('updateTime');
        const refreshBtn = document.getElementById('refreshBtn');
        const cnyInput = document.getElementById('cnyInput');
        const usdInput = document.getElementById('usdInput');
        const cnyErrorEl = document.getElementById('cnyError');
        const usdErrorEl = document.getElementById('usdError');
        const cnyResultEl = document.getElementById('cnyResult');
        const usdResultEl = document.getElementById('usdResult');

        // 显示错误信息
        function showError(message) {
            statusBar.innerHTML = `<span class="error-msg">${message}</span>`;
        }

        // 显示加载中
        function showLoading() {
            statusBar.innerHTML = '<span class="loading">正在加载汇率数据...</span>';
        }

        // 清空状态栏
        function clearStatus() {
            statusBar.innerHTML = '';
        }

        // 格式化数字，保留两位小数
        function formatNumber(value, decimals = 2) {
            return parseFloat(value).toFixed(decimals);
        }

        // 更新汇率显示
        function updateRateDisplay(rCnyUsd, rUsdCny, date) {
            rateCnyUsd = rCnyUsd;
            rateUsdCny = rUsdCny;
            rateCnyUsdEl.textContent = formatNumber(rCnyUsd, 4);
            rateUsdCnyEl.textContent = formatNumber(rUsdCny, 4);
            updateTimeEl.textContent = `最后更新：${date}`;
            // 汇率更新后重新计算当前输入框的内容
            computeCnyToUsd();
            computeUsdToCny();
        }

        // 获取汇率数据
        async function fetchRate() {
            try {
                const response = await fetch('/api/rate');
                if (!response.ok) {
                    const errData = await response.json();
                    throw new Error(errData.error || '请求失败');
                }
                const data = await response.json();
                if (!data.success) {
                    throw new Error(data.error || '数据异常');
                }
                updateRateDisplay(data.rate_cny_usd, data.rate_usd_cny, data.update_time);
                clearStatus();
                return true;
            } catch (error) {
                showError(error.message || '汇率数据获取失败，请稍后重试');
                return false;
            }
        }

        // 刷新汇率
        async function refreshRate() {
            if (isRefreshing) return;
            isRefreshing = true;
            refreshBtn.disabled = true;
            refreshBtn.textContent = '刷新中...';
            showLoading();
            await fetchRate();
            isRefreshing = false;
            refreshBtn.disabled = false;
            refreshBtn.textContent = '刷新汇率';
        }

        // 验证金额输入
        function validateAmount(valueStr) {
            if (valueStr.trim() === '') {
                return { valid: false, error: '请输入金额' };
            }
            const num = parseFloat(valueStr);
            if (isNaN(num)) {
                return { valid: false, error: '请输入有效的数字' };
            }
            if (num < 0) {
                return { valid: false, error: '金额不能为负数' };
            }
            return { valid: true, value: num };
        }

        // 人民币转美元计算
        function computeCnyToUsd() {
            const valStr = cnyInput.value;
            const validation = validateAmount(valStr);
            if (!validation.valid) {
                cnyErrorEl.textContent = validation.error;
                cnyResultEl.textContent = '请输入金额进行换算';
                return;
            }
            if (rateCnyUsd === null) {
                cnyErrorEl.textContent = '汇率数据尚未加载';
                return;
            }
            cnyErrorEl.textContent = '';
            const cny = validation.value;
            const usd = cny * rateCnyUsd;
            cnyResultEl.textContent = `${formatNumber(cny, 2)} CNY ≈ ${formatNumber(usd, 2)} USD`;
        }

        // 美元转人民币计算
        function computeUsdToCny() {
            const valStr = usdInput.value;
            const validation = validateAmount(valStr);
            if (!validation.valid) {
                usdErrorEl.textContent = validation.error;
                usdResultEl.textContent = '请输入金额进行换算';
                return;
            }
            if (rateUsdCny === null) {
                usdErrorEl.textContent = '汇率数据尚未加载';
                return;
            }
            usdErrorEl.textContent = '';
            const usd = validation.value;
            const cny = usd * rateUsdCny;
            usdResultEl.textContent = `${formatNumber(usd, 2)} USD ≈ ${formatNumber(cny, 2)} CNY`;
        }

        // 绑定输入事件
        cnyInput.addEventListener('input', computeCnyToUsd);
        usdInput.addEventListener('input', computeUsdToCny);

        // 页面初始化
        window.addEventListener('load', async () => {
            showLoading();
            await fetchRate();
            if (!rateCnyUsd) {
                // 如果获取失败，状态栏已显示错误
                refreshBtn.disabled = false;
                refreshBtn.textContent = '刷新汇率';
            }
        });
    </script>
</body>
</html>
'''

if __name__ == '__main__':
    app.run(debug=False, host='0.0.0.0', port=5000)
