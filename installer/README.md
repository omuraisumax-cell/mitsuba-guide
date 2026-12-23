# MitsubaSetup Windows x64（試験版 v0.1）

## 利用者向け

1. [Releases](https://github.com/omuraisumax-cell/mitsuba-guide/releases) の `MitsubaSetup.exe` と SHA256 確認ファイルを取得します。
2. EXE をダブルクリックすると、付属の Python と NumPy をユーザー専用領域に展開し、国税庁のタックスアンサー番号索引から公開 HTML を取得します。取得は直列・1.1 秒以上の間隔で行い、robots.txt の制限を守ります。初回は **15分以上** かかる場合があります。
3. SQLite と JSON を生成し、実アプリをループバック限定で起動、医療費控除の No.1120 を根拠付きで回答できるか確認します。
4. 成功後、デスクトップに「Mitsuba」ショートカットを作ります。普段はこれを開けばブラウザで利用できます。起動ウィンドウを閉じると終了します。

Windows 10/11 x64 の一般ユーザー向け。GPU、API キー、Python の事前インストール、管理者権限は不要です。初回のみインターネット接続が必要です。空き容量は余裕を見て1GB以上を推奨します（実測結果は検証報告を参照）。ARM64、初期状態の別PC、企業管理端末での実行は未検証です。公開版はLLMを呼び出さず、検索・ローカルルールのみです。年分別PDF等の追加資料の取得は別途必要です。

**署名について：** セットアップ自身は試験版のため Authenticode 未署名です。提供元・公開ソース・SHA256 を確認してください。Windowsや組織のセキュリティ規則で実行を拒否された場合は、無効化せず利用を見送ってください。Pythonランタイムそのものは公式署名を検証し、固定したSHA256を照合して同梱しています。

国税庁の公開HTMLのみを取得します。国税庁の[利用規約](https://www.nta.go.jp/chuijiko/copy.htm)を確認してください。Mitsubaは国税庁の公式サービスではなく、個別の申告判断・送信・納付の代行はしません。個人情報や税務機密を入力しないでください。

## 失敗・再開

- 通信切断、サイト制限、一部取得失敗の場合、完了扱いにせず停止します。キャッシュを保持するので、原因解消後に同じEXEを再実行できます。401/403/429/503 に遭遇した場合は直ちに中断し、制限を確認するまで再試行しないでください。
- システムのPython、PATH、既存Mitsuba、ネットワーク設定は変更しません。
- インストール先は `%LOCALAPPDATA%\MitsubaGuide\v0.1` 。失敗時は同フォルダの `setup-error.txt` を確認します（ローカルパスが含まれるので、公開Issueにそのまま貼らないでください）。
- 別のMitsubaショートカットがある場合は上書きしません。同じペイロードの再実行は可能ですが、異なるビルドを既存版に上書きしません。自動アップデートは実装していません。
- 利用をやめる場合は起動中のアプリを閉じ、このセットアップが作ったショートカットとインストールフォルダのみを削除してください。他のMitsuba環境は削除しないでください。

## 開発者向けビルド

公開リポジトリを取得し、WindowsのPowerShellで `./installer/build.ps1` を実行します。Windows標準の .NET Framework C# コンパイラを使用し、`build-setup/MitsubaSetup.exe` とSHA256を生成します。

- Python 3.14.10 embeddable x64：公式配布 [Python.org](https://www.python.org/downloads/release/python-31410/) / PSF License
- NumPy 2.5.5 cp314 x64 wheel：[PyPI](https://pypi.org/project/numpy/2.5.5/) / BSD系および同梱依存ライセンス
- 各公式アーカイブのSHA256は build.ps1 に固定。Python実行ファイルのAuthenticodeも確認。各ランタイムのライセンス一式を保持します。
- 公開リポジトリの追跡対象ソースのみ同梱。資料DB、非公開設定、APIキー、LLMのモデル、個人用画像は含めません。
- テスト: `MitsubaSetup.exe --smoke-test` は20件を取得、`--full-test` は全件を取得します。どちらも通常インストールと分離した `%LOCALAPPDATA%\MitsubaGuide-SetupTest\v0.1` を使用し、ショートカットは試験フォルダ内に作成します。全件試験は20件試験のキャッシュも引き継げます。同一ビルドのみ再開可能です。


[実機検証結果](TEST_REPORT.md)
