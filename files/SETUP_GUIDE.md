# LINE × Claude AI チャットボット セットアップガイド

## 📋 全体の流れ

1. 必要なAPIキーを取得する
2. コードをGitHubにアップロードする
3. Renderにデプロイする
4. LINE DevelopersでWebhookを設定する

---

## ステップ 1: APIキーの取得

### LINE Messaging API

1. [LINE Developers](https://developers.line.biz/) にログイン
2. 「プロバイダー」を新規作成（または既存のものを選択）
3. 「Messaging API」チャネルを新規作成
4. 以下の2つをメモしておく：
   - **チャネルシークレット**（「チャネル基本設定」タブ）
   - **チャネルアクセストークン**（「Messaging API設定」タブで発行）
5. 同じタブで「応答メッセージ」を **無効** にする
   （LINE公式アカウント管理画面 → 応答設定 → 応答メッセージ: オフ）

### Anthropic Claude API

1. [Anthropic Console](https://console.anthropic.com/) にアクセス
2. アカウントを作成してログイン
3. 「API Keys」から新しいキーを作成してメモしておく

---

## ステップ 2: GitHubにコードをアップロード

```bash
# 新しいリポジトリを作成して、以下のファイルをアップロード
# - app.py
# - requirements.txt
# - render.yaml
```

GitHub上で新しいリポジトリを作成し、3つのファイルをアップロードしてください。

---

## ステップ 3: Renderにデプロイ

1. [Render](https://render.com/) にGitHubアカウントでサインアップ
2. ダッシュボードから「New +」→「Web Service」を選択
3. GitHubリポジトリを接続
4. 設定：
   - **Name**: `line-claude-bot`（任意）
   - **Runtime**: `Python`
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app --bind 0.0.0.0:$PORT`
5. 「Environment Variables」に以下を追加：

   | Key | Value |
   |-----|-------|
   | `LINE_CHANNEL_ACCESS_TOKEN` | ステップ1でメモしたトークン |
   | `LINE_CHANNEL_SECRET` | ステップ1でメモしたシークレット |
   | `ANTHROPIC_API_KEY` | ステップ1でメモしたAPIキー |

6. 「Create Web Service」をクリック → デプロイ開始

デプロイ完了後、`https://あなたのアプリ名.onrender.com` というURLが発行されます。

---

## ステップ 4: LINE Webhook の設定

1. LINE Developers コンソールに戻る
2. 作成したチャネルの「Messaging API設定」タブを開く
3. 「Webhook URL」に以下を入力：

   ```
   https://あなたのアプリ名.onrender.com/callback
   ```

4. 「Webhookの利用」を **オン** にする
5. 「検証」ボタンを押して成功すればOK！

---

## 🎉 完成！

LINEアプリでボットのQRコード（Messaging API設定タブに表示）を読み取って友だち追加すれば、
メッセージを送るとClaude AIが返答してくれます！

### 使い方
- 普通にメッセージを送ると、AIが返答
- 「リセット」と送ると会話履歴がクリアされます

---

## ⚠️ 注意事項

- **Render無料プラン**: 15分間アクセスがないとスリープします。
  最初のメッセージに少し時間がかかることがあります。
- **Anthropic API**: 従量課金です。Sonnet モデルを使用しているため比較的安価ですが、
  使いすぎには注意してください。
- **会話履歴**: メモリ内に保持しているため、サーバー再起動でリセットされます。
  永続化したい場合はRedisやDBの導入を検討してください。

---

## 🔧 カスタマイズ

### AIの性格を変えたい場合
`app.py` の `system` パラメータを編集してください：

```python
system="あなたは関西弁で話すユーモラスなAIアシスタントです。"
```

### 使用モデルを変えたい場合
`app.py` の `model` パラメータを変更：

```python
model="claude-sonnet-4-20250514"   # バランス型（デフォルト）
model="claude-haiku-4-5-20251001"  # 高速・低コスト
```
