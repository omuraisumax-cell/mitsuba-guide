# Mitsuba Core 試験版：使い方

Mitsuba Coreは、国税庁の公開資料をもとに、一般的な税の質問を調べる試験版です。回答と一緒に、対象年分と根拠を確認できます。手引きに加え、公開用ソースと架空例の体験デモを公開しています。個人運用の試験版は一般公開していません。

## Windowsで簡単に導入する（試験版）

MitsubaSetup.exe のソースと試験結果を公開しています（バイナリの配布は準備中）。配布後は [Releases](https://github.com/omuraisumax-cell/mitsuba-guide/releases) から取得し、ダブルクリックするだけで専用実行環境、国税庁の公開資料、検索データベースを準備します。最初の動作確認が成功すると「Mitsuba」ショートカットが作られます。GPU・Pythonの事前導入・有料APIキーは不要です。初回は資料取得に15分以上かかる場合があります。Windowsのセキュリティ規則を変更しないでください。

[セットアップの詳細・安全性・再開方法・ビルド手順](installer/README.md)

## 利用条件・お問い合わせ

Mitsubaのソースコードは、**個人が私的に試用・利用する範囲**であれば、事前の連絡は不要です。

企業・団体・行政機関などでの利用、業務・商用利用、再配布、他のサービスへの組み込みを希望する場合は、**利用前に [GitHub Issues](https://github.com/omuraisumax-cell/mitsuba-guide/issues/new) から作者へご相談ください。** Issueは公開されるため、個人情報・税務資料・社内情報は記載せず、用途の概要だけお知らせください。

### Usage and licensing inquiries

Individuals may try and use the Mitsuba source code for personal, non-commercial purposes without contacting the author first. For organizational, work-related or commercial use, redistribution, or integration into another service, please [contact the author via GitHub Issues](https://github.com/omuraisumax-cell/mitsuba-guide/issues/new) before use. Issues are public; share only a brief description of your intended use, not personal, tax, or confidential information.

## スマートフォンに追加する

1. 試験版を利用できる環境で、管理者から案内されたHTTPSのURLをChromeで開きます。
2. 右上の「⋮」から「ホーム画面に追加」を選びます。「インストール」が表示されたら選びます。
3. ホーム画面のMitsubaを開きます。接続できない場合は、案内されたネットワークに接続しているか、試験版のサーバーが稼働しているかを確認してください。

## 質問する

1. 公開デモでは架空の質問例を選び、入力と根拠の見方を試せます。
2. 自分で質問するときは、対象の年分と、何を確認したいかを書きます。「収入」と「所得」は区別してください。医療費なら支払額と保険金などの補填額を分けると、追加確認が少なくなります。
3. 回答の根拠を展開して、国税庁の原文を確認します。「対象年分」と「法令等基準日」は別なので、どちらも確認してください。
4. 「追加確認」が出たら、聞かれた条件を補います。「回答保留」は、適用できる根拠や情報が不足している状態です。表示された参考資料だけで結論を決めないでください。

本名、住所、マイナンバー、実在する納税者の資料などは入力しないでください。試験版は、個別の申告判断・提出・納付を代行しません。

## 公式資料

- [国税庁 タックスアンサー](https://www.nta.go.jp/taxes/shiraberu/taxanswer/code/index.htm)
- [国税庁 年分別の確定申告の手引き](https://www.nta.go.jp/taxes/shiraberu/shinkoku/tebiki/index.htm)

国税庁の手引きの転載ではありません。公式資料は上のリンクからご確認ください。

## 開発差分

- [個別質問をローカルで受け付ける変更差分](examples/local-case-intake/)

## AIインタビュー（ローカルで起動した公開ソース）

質問欄の下の「AIインタビューを始める」から、医療費控除・給与所得控除の相談を一問ずつ進められます。わからない項目は保留でき、同じ段階の前の質問に戻って訂正できます。計算は確認済みの条件だけを使い、国税庁の根拠を表示します。入力は外部AIへ送信しません。

文字サイズや用語の補足も選べます。この機能は公開ソースを手元で起動すると試せます。下のAIインタビュー体験デモでも、架空の選択肢で一問ずつ進められます。

## ソースと体験デモ

- [公開用のソース一式](source/)
- [Mitsuba 体験デモ](https://omuraisumax-cell.github.io/mitsuba-guide/)（架空ケースのみ・入力送信なし）
- [English AI Interview demo](https://omuraisumax-cell.github.io/mitsuba-guide/interview/?lang=en) (fictional cases; questions are not stored or sent)
- [AIインタビュー体験デモ](https://omuraisumax-cell.github.io/mitsuba-guide/interview/)（医療費・給与所得を一問ずつ確認）

### English preview

The language selector in the local app switches between 日本語 and English. English supports selected overviews and guided calculations for employment income and the basic deduction (2024–2026), plus the 2025 medical expense deduction calculator. The original NTA materials remain in Japanese. The English preview recognizes supported phrases rather than translating arbitrary cases. It does not send questions to external translation or AI services. The public demo is a separate, fictional walk-through for medical expenses and salary, not the local rule engine.
