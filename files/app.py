import os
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
from anthropic import Anthropic

app = Flask(__name__)

# ===== 設定 =====
# 環境変数から読み込み（Render等のホスティングサービスで設定）
LINE_CHANNEL_ACCESS_TOKEN = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "")
LINE_CHANNEL_SECRET = os.environ.get("LINE_CHANNEL_SECRET", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# LINE SDK の設定
configuration = Configuration(access_token=LINE_CHANNEL_ACCESS_TOKEN)
handler = WebhookHandler(LINE_CHANNEL_SECRET)

# Claude API クライアント
claude_client = Anthropic(api_key=ANTHROPIC_API_KEY)

# ユーザーごとの会話履歴を保持（簡易版：メモリ内）
# 本番環境ではRedisやDBを使うことを推奨
conversation_history: dict[str, list[dict]] = {}
MAX_HISTORY = 20  # 保持するメッセージ数の上限


def get_claude_response(user_id: str, user_message: str) -> str:
    """Claude API にメッセージを送信し、応答を取得する"""

    # ユーザーの会話履歴を取得（なければ新規作成）
    if user_id not in conversation_history:
        conversation_history[user_id] = []

    history = conversation_history[user_id]

    # ユーザーメッセージを履歴に追加
    history.append({"role": "user", "content": user_message})

    # 履歴が長すぎる場合は古いものを削除
    if len(history) > MAX_HISTORY:
        history = history[-MAX_HISTORY:]
        conversation_history[user_id] = history

    try:
        response = claude_client.messages.create(
            model="claude-sonnet-4-20250514",  # コスパの良い Sonnet を使用
            max_tokens=1024,
            system="あなたはLINEで会話する親しみやすいAIアシスタントです。"
                   "簡潔で分かりやすい日本語で回答してください。"
                   "LINEのメッセージなので、長すぎない回答を心がけてください。",
            messages=history,
        )

        assistant_message = response.content[0].text

        # アシスタントの応答を履歴に追加
        history.append({"role": "assistant", "content": assistant_message})

        return assistant_message

    except Exception as e:
        print(f"Claude API Error: {e}")
        return "すみません、エラーが発生しました。もう一度お試しください。"


# ===== Webhook エンドポイント =====
@app.route("/callback", methods=["POST"])
def callback():
    """LINEからのWebhookを受け取るエンドポイント"""
    signature = request.headers.get("X-Line-Signature", "")
    body = request.get_data(as_text=True)

    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        abort(400)

    return "OK"


@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event: MessageEvent):
    """テキストメッセージを受信したときの処理"""
    user_id = event.source.user_id
    user_message = event.message.text

    # 「リセット」で会話履歴をクリア
    if user_message.strip() in ("リセット", "reset", "クリア"):
        conversation_history.pop(user_id, None)
        reply_text = "会話履歴をリセットしました！新しい会話を始めましょう。"
    else:
        # Claude から応答を取得
        reply_text = get_claude_response(user_id, user_message)

    # LINE に返信
    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        line_bot_api.reply_message(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=reply_text)],
            )
        )


# ===== ヘルスチェック =====
@app.route("/", methods=["GET"])
def health_check():
    return "LINE Claude Bot is running!"


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    app.run(host="0.0.0.0", port=port)
