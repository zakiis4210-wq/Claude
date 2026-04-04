import os
import json
import re
from flask import Flask, request, abort
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    ReplyMessageRequest,
    TextMessage,
)
from linebot.v3.webhooks import MessageEvent, TextMessageContent

app = Flask(__name__)

# 環境変数から読み込み（絶対にコードに直接書かない）
CHANNEL_SECRET = os.environ.get("LINE_CHANNEL_SECRET", "")
CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")

configuration = Configuration(access_token=CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(CHANNEL_SECRET)

# --- データ保存（JSONファイルベース） ---
DATA_FILE = "inventory.json"


def load_inventory():
    """在庫データを読み込む"""
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"食材": [], "日用品": []}


def save_inventory(data):
    """在庫データを保存する"""
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# --- 食材 vs 日用品の分類 ---
DAILY_GOODS_KEYWORDS = [
    "洗剤", "シャンプー", "リンス", "コンディショナー", "ボディソープ",
    "石鹸", "せっけん", "歯磨き", "歯ブラシ", "ティッシュ", "トイレットペーパー",
    "キッチンペーパー", "ラップ", "アルミホイル", "ゴミ袋", "スポンジ",
    "柔軟剤", "漂白剤", "消臭", "芳香剤", "電池", "電球", "乾電池",
    "生理用品", "ナプキン", "綿棒", "コットン", "マスク", "除菌",
    "ハンドソープ", "食器用洗剤", "洗濯", "掃除", "モップ", "雑巾",
    "ブラシ", "フィルター", "ゴム手袋", "ジップロック", "保存袋",
]


def classify_item(item_name):
    """アイテムを食材か日用品に分類する"""
    for keyword in DAILY_GOODS_KEYWORDS:
        if keyword in item_name:
            return "日用品"
    return "食材"


# --- メッセージ処理 ---

def parse_receipt_items(text):
    """レシート入力からアイテムリストを抽出する
    対応フォーマット:
      - カンマ区切り: 牛乳, 食パン, 洗剤
      - 改行区切り
      - スペース区切り
    """
    # 「追加」「買った」などのプレフィックスを除去
    text = re.sub(r"^(追加|買った|買ってきた|購入)[：:\s]*", "", text.strip())

    # カンマ、読点、改行、全角スペースで分割
    items = re.split(r"[,、\n\s　]+", text)
    # 空文字を除去
    return [item.strip() for item in items if item.strip()]


def handle_add_items(items):
    """アイテムを在庫に追加する"""
    inventory = load_inventory()
    added_food = []
    added_daily = []

    for item in items:
        category = classify_item(item)
        if item not in inventory[category]:
            inventory[category].append(item)
            if category == "食材":
                added_food.append(item)
            else:
                added_daily.append(item)

    save_inventory(inventory)

    lines = ["在庫に追加しました！\n"]
    if added_food:
        lines.append(f"🥬 食材: {', '.join(added_food)}")
    if added_daily:
        lines.append(f"🧴 日用品: {', '.join(added_daily)}")
    if not added_food and not added_daily:
        lines = ["すべて登録済みです。"]

    return "\n".join(lines)


def handle_remove_item(text):
    """「〇〇がなくなった」で在庫から削除する"""
    # 「〇〇がなくなった」「〇〇切れた」「〇〇使い切った」などに対応
    match = re.match(
        r"(.+?)(?:が|を)?(?:なくなった|切れた|使い切った|なくなりました|切れました|使い切りました|消費した|消費しました)",
        text.strip(),
    )
    if not match:
        return None

    item_name = match.group(1).strip()
    inventory = load_inventory()
    removed = False

    for category in ["食材", "日用品"]:
        if item_name in inventory[category]:
            inventory[category].remove(item_name)
            removed = True
            save_inventory(inventory)
            return f"「{item_name}」をリストから削除しました！"

    return f"「{item_name}」はリストに見つかりませんでした。"


def handle_list():
    """在庫一覧を表示する"""
    inventory = load_inventory()
    food = inventory.get("食材", [])
    daily = inventory.get("日用品", [])

    if not food and not daily:
        return "在庫リストは空です。\nレシートの内容を送信して追加してください！"

    lines = ["📦 現在の在庫一覧\n"]

    if food:
        lines.append("🥬 食材:")
        for i, item in enumerate(food, 1):
            lines.append(f"  {i}. {item}")

    if daily:
        lines.append("\n🧴 日用品:")
        for i, item in enumerate(daily, 1):
            lines.append(f"  {i}. {item}")

    lines.append(f"\n合計: {len(food) + len(daily)}品")
    return "\n".join(lines)


def handle_help():
    """使い方を表示する"""
    return (
        "📖 使い方\n\n"
        "【追加】\n"
        "レシートの商品名を送信\n"
        "例: 牛乳, 食パン, 洗剤, 醤油\n\n"
        "【一覧】\n"
        "「リスト」と送信\n\n"
        "【削除】\n"
        "「〇〇がなくなった」と送信\n"
        "例: 牛乳がなくなった\n\n"
        "【全削除】\n"
        "「リセット」と送信\n\n"
        "【ヘルプ】\n"
        "「使い方」と送信"
    )


def handle_reset():
    """在庫を全削除する"""
    save_inventory({"食材": [], "日用品": []})
    return "在庫リストをすべて削除しました。"


# --- LINE Webhook ---

@app.route("/callback", methods=["POST"])
def callback():
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data(as_text=True)

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)

    return "OK"


@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    text = event.message.text.strip()

    # コマンド判定
    if text in ("リスト", "一覧", "在庫", "確認"):
        reply = handle_list()
    elif text in ("使い方", "ヘルプ", "help"):
        reply = handle_help()
    elif text in ("リセット", "全削除"):
        reply = handle_reset()
    else:
        # 「〇〇がなくなった」系の削除判定
        remove_result = handle_remove_item(text)
        if remove_result:
            reply = remove_result
        else:
            # それ以外はレシート入力として処理
            items = parse_receipt_items(text)
            if items:
                reply = handle_add_items(items)
            else:
                reply = handle_help()

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=reply)],
            )
        )


# --- 起動 ---

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
