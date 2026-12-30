# KaruteData 2.0 と対AI MBTI

[types_catalog.py](../scripts/types_catalog.py) の `SCHEMA_VERSION = "2.0"` に対応。UTF-8 の JSON オブジェクトを作る。`validate_karute_data` は構造と値、`check_public_safety` は文字列中の公開リスクを検査する。どちらも問題がなければ `[]` を返す。

## 表の読み方

- 左列はオブジェクトのパス。右列はその直下のキーと値の条件。表にある全項目が必須で、末尾に `?` を付けた項目だけ省略可。表記の記号はキーに含めない。
- `title(1..30)` は1〜30字、`title(1+)` は1字以上で上限なし。文字列は前後の空白を除いた Python の `len(value.strip())` で数える。空白だけの文字列は不可。
- `axes[4]` はオブジェクト4件の配列。`items[2..4](16+)` は各16字以上の文字列を2〜4件。`score(数値)` は0〜100の整数または小数で、真偽値は不可。`[24](数値)` はその数値が24個。範囲の両端を含む。
- `(タイプ)` は末尾の16コードのいずれか。型や長さの検査に加え、名称と軸記号を辞書に照合する。`share` の総和に検査条件はない。

| パス | フィールド |
| --- | --- |
| `$` | `version("2.0")`、`period(1..24)`、`nextPeriod(1..24)`、`report`、`publicShare` |

対象期間と計画期間は文字列で指定する（例 `"2026"` と `"2027"`）。期間が変わっても `trajectory2026`、`strategy2027`、`plan2027Theme` のキー名は固定。ファイル名に使う期間には識別情報を含めない。

## report — 本人専用HTMLとA4 PDF

以下の左列は `report.` を省略。各見出しの下の表を合わせて9個の必須オブジェクトになる。第7章の計画は第6章と同じ `strategy2027` に格納する。

### 表紙と総評

| パス | フィールド |
| --- | --- |
| `profile` | `displayName(1+)`、`title(1+)`、`essence(1+)`、`mindType(1+)`、`enneagram(1+)`、`iqBand(1+)`、`eqBand(1+)`、`iqEqNote(1+)`、`bestPartner(1+)` |
| `executiveSummary` | `headline(12+)`、`overview(200+)`、`rareIntersection(120+)` |

### 第1章　対AI MBTI

| パス | フィールド |
| --- | --- |
| `aiMbtiAnalysis` | `code(タイプ)`、`name(2..32)`、`archetypeThesis(150+)`、`quoteFromAi(16+)`、`axes[4]`、`optimalAiArchitecture[3..4]`、`collaborationBlindspots[2..4](16+)` |
| `aiMbtiAnalysis.axes[]` | `key(軸)`、`leftCode(1..1)`、`rightCode(1..1)`、`leftLabel(1..12)`、`rightLabel(1..12)`、`scoreLeft(数値)`、`deepAnalysis(80+)`、`winningPattern(16+)`、`failurePattern(16+)` |
| `aiMbtiAnalysis.optimalAiArchitecture[]` | `role(1+)`、`recommendedTrait(12+)`、`howToPrompt(16+)` |

### 第2章　知能6領域とEQ

| パス | フィールド |
| --- | --- |
| `cognitionAndEmotion` | `cognitiveStyleSummary(100+)`、`radar6[6]`、`eqDynamics` |
| `cognitionAndEmotion.radar6[]` | `label(1..18)`、`score(数値)`、`deepDive(90+)`、`observedBehaviors[2..3](10+)` |
| `cognitionAndEmotion.eqDynamics` | `biasCorrectionDetail(90+)`、`dimensions[2..4]`、`flowTriggers[3..4](8+)`、`frictionTriggers[3..4](8+)` |
| `cognitionAndEmotion.eqDynamics.dimensions[]` | `label(1+)`、`score(数値)`、`detail(24+)` |

### 第3章　性格と才能

| パス | フィールド |
| --- | --- |
| `personalityAndTalents` | `bigFiveSliders[5]`、`jungFunctions[4]`、`enneagramDynamics`、`topTalents[6]`、`relationshipManual` |
| `personalityAndTalents.bigFiveSliders[]` | `leftLabel(1..18)`、`rightLabel(1..18)`、`value(数値)`、`splitNote(6+)`、`deepDive(70+)` |
| `personalityAndTalents.jungFunctions[]` | `slot(1+)`、`code(2..4)`、`name(1+)`、`manifestation(60+)` |
| `personalityAndTalents.enneagramDynamics` | `type(1+)`、`coreDrive(1+)`、`growthDirection(1+)`、`stressDirection(1+)` |
| `personalityAndTalents.topTalents[]` | `name(1+)`、`strength(16+)`、`overuseTrap(16+)` |
| `personalityAndTalents.relationshipManual` | `workPartners(24+)`、`personalPartners(24+)`、`frictionPartners(24+)`、`externalPerception(24+)` |

### 第4章　軌跡と隠れクセ

| パス | フィールド |
| --- | --- |
| `trajectory2026` | `themePortfolio[3..6]`、`timelinePhases[4..6]`、`hiddenPatterns[2..3]`、`rhythmAnalysis` |
| `trajectory2026.themePortfolio[]` | `label(1+)`、`share(数値)`、`analysis(60+)` |
| `trajectory2026.timelinePhases[]` | `period(1+)`、`title(1+)`、`analysis(80+)` |
| `trajectory2026.hiddenPatterns[]` | `title(1+)`、`goodCondition(12+)`、`stallCondition(12+)`、`mechanism(90+)` |
| `trajectory2026.rhythmAnalysis` | `hourlyActivity[24](数値)`、`weekdayActivity[7](数値)`、`peakWindow(1+)`、`chronotypeInsight(80+)` |

時間は0〜23時、曜日は月〜日の順。それぞれ最多の枠を100とする相対値で記す。時刻不明時は該当配列をすべて0にし、`peakWindow` と解説に「時刻情報なし・判定保留」と制約を記す。発話量だけから集中力や成果は判定できない。

### 第5章　つまずきと習慣

| パス | フィールド |
| --- | --- |
| `failureLoopsAndManual` | `failureLoops[4]`、`thriveEnvironments[3..5](8+)`、`drainEnvironments[3..5](8+)`、`habitPatches[3]` |
| `failureLoopsAndManual.failureLoops[]` | `title(1+)`、`trigger(12+)`、`chain(80+)`、`cost(12+)`、`countermeasure(16+)` |
| `failureLoopsAndManual.habitPatches[]` | `title(1+)`、`when(1+)`、`protocol(70+)`、`expectedEffect(12+)` |

### 第6章　勝負テーマと3つの賭け

| パス | フィールド |
| --- | --- |
| `strategy2027` | `theme(8+)`、`northStar(16+)`、`strategicThesis(180+)`、`threeBets[3]`、`delegationMatrix`、`first30Days[4]`、`tomorrowFirstPrompt(30+)` |
| `strategy2027.threeBets[]` | `title(1+)`、`whyYou(70+)`、`mvpExperiment(16+)`、`reviewCriteria(16+)` |
| `strategy2027.delegationMatrix` | `delegateToAi[3..5](8+)`、`keepHuman[3..4](8+)`、`stopDoing[3..4](8+)` |

### 第7章　最初の30日と分析前提

| パス | フィールド |
| --- | --- |
| `strategy2027.first30Days[]` | `week(1+)`、`focus(1+)`、`deliverable(10+)`、`checkCriteria(10+)` |
| `meta` | `generatedAt(1+)`、`sourcesSummary(1+)`、`biasNote(1+)`、`disclaimer(1+)` |

`strategy2027.tomorrowFirstPrompt` は第1週の行動を始めるための完成した依頼文。`meta` には対象範囲、偏り、専門診断ではない旨を記す。本人専用でも生ログ、秘密、識別可能な出典は書かない。

## publicShare — 公開用HTML、19秒動画、PNG、投稿案

**ここからは未知キー禁止。** `publicShare` 本体、配列内の各オブジェクト、`xShare` に下表以外のキーを足せない。`publicSafe` は JSON の真偽値 `true` のみ。`aiMbtiCode` は `report.aiMbtiAnalysis.code` と一致させる。公開用の軸には分析文を入れない。

| パス | フィールド |
| --- | --- |
| `publicShare` | `publicSafe(true)`、`displayName(1..24)`、`title(1..30)`、`catchcopy(1..38)`、`aiMbtiCode(タイプ)`、`aiMbtiName(1..24)`、`quoteFromAi(1..76)`、`mindType(1..22)`、`iqBand(1..20)`、`eqBand(1..20)`、`axes[4]`、`radar6[6]`、`topThemes[3..4]`、`peakWindow(1..38)`、`hourlyActivity[24](数値)`、`topStrengths[2]`、`topTraps[2]`、`plan2027Theme(1..30)`、`betsShort[3]`、`delegateShort(1..36)`、`keepHumanShort(1..36)`、`xShare` |
| `publicShare.axes[]` | `key(軸)`、`leftCode(1..1)`、`rightCode(1..1)`、`leftLabel(1..12)`、`rightLabel(1..12)`、`scoreLeft(数値)` |
| `publicShare.radar6[]` | `label(1..12)`、`score(数値)` |
| `publicShare.topThemes[]` | `label(1..18)`、`share(数値)` |
| `publicShare.topStrengths[]` | `title(1..18)`、`detail(1..54)` |
| `publicShare.topTraps[]` | `title(1..18)`、`detail(1..54)` |
| `publicShare.betsShort[]` | `title(1..20)`、`action(1..52)` |
| `publicShare.xShare` | `postText(1..420)`、`hashtags[1..4](1..24)`、`replyNote?(1..220)` |

`postText` は生URL禁止（検査パターンは `https?://\S+`）。`build.py` では期間と公開データ全体でHTTP・HTTPSの生URLを拒否する。420字はデータ上限で、Xの投稿可否は別途確認する。`replyNote` は任意の返信用メモ。`quoteFromAi` は印象を表す創作文にし、発言原文を引用しない。公開を避けたい推定値には「非公開」と書く。

## 対AI MBTI の4軸

`key(軸)` は表の順に固定。両方の `axes` で、`scoreLeft` が50以上なら左、50未満なら右の記号を順につなぐ。コードの推定には辞書の記号を使う。検証関数は `leftCode` などの文字列長を調べるため、表記の一致は作成者も確認する。

| key | leftCode | leftLabel | rightCode | rightLabel |
| --- | --- | --- | --- | --- |
| drive | D | 総監督 | C | 伴走共創 |
| spec | S | 仕様構造 | V | 直観試作 |
| verify | A | 懐疑監査 | T | 信頼加速 |
| scope | F | 多刀流 | M | 一点深化 |

## 対AI MBTI 全16タイプ

| コード | 名称 | 特徴 | AIと組むときの落とし穴 |
| --- | --- | --- | --- |
| DSAF | 多面統率の設計参謀 | 仕様を切り分けて複数のAIに並列実行させ、独立監査で仕上げる司令塔。 | 細部仕様と検品を同時並行しすぎて、自分の確認待ちがボトルネックになりやすい。 |
| DSAM | 鉄壁の仕様アーキテクト | 一つの重要基盤に仕様と検査ゲートを敷き詰め、破綻しない成果物へ鍛え上げる。 | 完璧な設計図を練りすぎて、まず動かして確かめる一歩が遅れがち。 |
| DSTF | 高速ライン工場長 | 明確な手順とテンプレで複数案件を同時に流し、AIを信じて圧倒的スループットを出す。 | 前提ズレのまま並列化すると、間違った成果物まで量産されてしまう。 |
| DSTM | 一点突破の艦長 | 勝負の1案件に明確な設計指針を与え、AIを全力推進させて一気に完成まで持っていく。 | 勢いに任せて信頼を置きすぎると、エッジケースの取りこぼしに後から気づきやすい。 |
| DVAF | 多AI総監督 | 直観と美意識で複数案件を同時点火し、違う得意分野のAI同士で監査させて尖らせる。 | 脳内の絶対基準が後出しになると、9割できた成果物ごと作り直しが増える。 |
| DVAM | 孤高の鬼ディレクター | ひとつの作品や体験に高い審美眼で何度もダメ出しを入れ、妥協のない100点へ磨く。 | 言葉にしにくい理想像を追い続けると、公開タイミングが無限に後ろ倒しになる。 |
| DVTF | 爆速プロトタイプ開拓者 | 閃きをその場でAIに丸投げして形にし、次々と新しい実験作を世に放つ発明家。 | 作るスピードが整理・保守を上回り、完成間近の宝物が倉庫で眠りやすい。 |
| DVTM | 熱血の単独プロデューサー | これと決めた1本のビジョンをAIに委ね、勢いと熱量で一気にデモから公開まで押し切る。 | 熱量が冷める前か公開前に確認を省くと、思わぬ事実誤認やバグが残りやすい。 |
| CSAF | 冷静な編集デスク | AIと論点を整理しながら複数テーマを横断し、一次情報と構造の検証で品質を担保する。 | 確認事項を丁寧に広げすぎて、結論を出す前に調査自体が長引きやすい。 |
| CSAM | 深掘りの壁打ち参謀 | 1つの難題に対してAIと往復対話し、仮説と反証を構造化しながら解を研ぎ澄ます。 | 議論の完成度を上げすぎて、現実世界でのテスト投入が遅くなりがち。 |
| CSTF | 自在な知的マネージャー | 段取りと相談のバランスが良く、AIを優秀な部下として多ジャンルの実務を軽やかに回す。 | 気持ちよく合意が進みやすいため、AIのもっともらしい誤りをそのまま採用しやすい。 |
| CSTM | 丁寧な研究パートナー | 1つのテーマを順序立てて相談し、AIとの協働で着実に知識や作品を積み上げる。 | 手順の安心感を優先するあまり、想定外の近道や別解を試す機会が減りがち。 |
| CVAF | 審美眼の共同演出家 | 雑談と直観から多方面のアイデアを引き出し、違和感の言語化で独自の世界観に仕上げる。 | 案を広げる楽しさが勝ち、1案を最後まで絞り切る局面でエネルギーを使いやすい。 |
| CVAM | 静かな職人プロデューサー | 1つの表現やプロダクトに寄り添い、AIと対話しながら納得いく質感まで検証を重ねる。 | こだわりを丁寧に抱え込みすぎて、外部に試作品を見せて反応を得るのが遅れやすい。 |
| CVTF | 閃きの雑談クリエイター | 日常の思いつきを気軽にAIと膨らませ、ジャンルの垣根なく面白い種を量産する。 | 発想が楽しすぎてログの中に神アイデアが埋もれ、検証と実装に届きにくい。 |
| CVTM | 共鳴型の旅する探究者 | 今の自分の関心やモヤモヤをAIと素直に言語化し、1つのテーマをじっくり育てていく。 | AIの優しい肯定に安心してしまい、外へ踏み出す具体的な一歩がぼやけやすい。 |
