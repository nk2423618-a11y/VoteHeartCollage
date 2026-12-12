from pathlib import Path

root = Path("VoteHeartCollageAndroid")
gradle_path = root / "app/build.gradle.kts"
gradle = gradle_path.read_text()
latin_dep = 'implementation("com.google.mlkit:text-recognition:16.0.1")'
korean_dep = 'implementation("com.google.mlkit:text-recognition-korean:16.0.1")'
if korean_dep not in gradle:
    if latin_dep not in gradle:
        raise SystemExit("ML Kit dependency not found")
    gradle = gradle.replace(latin_dep, latin_dep + "\n    " + korean_dep)
    gradle_path.write_text(gradle)

source_path = root / "app/src/main/java/com/example/voteheart/MainActivity.kt"
source = source_path.read_text()
latin_import = "import com.google.mlkit.vision.text.latin.TextRecognizerOptions"
korean_import = "import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions"
if korean_import not in source:
    source = source.replace(latin_import, latin_import + "\n" + korean_import)

start = source.index("    private fun makeCollage() {")
end = source.index("    private fun resizeForMemory", start)
replacement = '''    private fun makeCollage() {
        if (selectedUris.isEmpty()) {
            status.text = "먼저 인증서 이미지를 선택해 주세요."
            return
        }
        val names = nicknameInput.text.toString().lines().map { it.trim() }
            .filter { it.isNotEmpty() }
        val latinRecognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
        val koreanRecognizer = TextRecognition.getClient(KoreanTextRecognizerOptions.Builder().build())
        val results = mutableListOf<Bitmap>()
        status.text = "한글·영문·숫자를 분석하고 있어요…"
        processNext(0, names, latinRecognizer, koreanRecognizer, results)
    }

    private fun processNext(
        index: Int,
        names: List<String>,
        latinRecognizer: com.google.mlkit.vision.text.TextRecognizer,
        koreanRecognizer: com.google.mlkit.vision.text.TextRecognizer,
        results: MutableList<Bitmap>
    ) {
        if (index >= selectedUris.size) {
            latinRecognizer.close()
            koreanRecognizer.close()
            processed.clear()
            processed.addAll(results)
            finalCollage = buildGrid(results, watermarkInput.text.toString())
            preview.setImageBitmap(finalCollage)
            status.text = "완료! 결과를 확인한 뒤 저장하세요."
            return
        }
        try {
            val uri = selectedUris[index]
            val sourceBitmap = contentResolver.openInputStream(uri).use { BitmapFactory.decodeStream(it) }
                ?: throw IllegalArgumentException("이미지를 읽을 수 없습니다.")
            val bitmap = resizeForMemory(sourceBitmap)
            val image = InputImage.fromBitmap(bitmap, 0)
            latinRecognizer.process(image)
                .addOnSuccessListener { latinText ->
                    val latinMasked = maskText(bitmap, latinText, names)
                    koreanRecognizer.process(image)
                        .addOnSuccessListener { koreanText ->
                            results.add(maskText(latinMasked, koreanText, names))
                            status.text = "한글·영문·숫자 인식 중…"
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                        .addOnFailureListener {
                            results.add(latinMasked)
                            status.text = "한글 인식 실패 이미지가 있어요. 반드시 직접 확인하세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                }
                .addOnFailureListener {
                    koreanRecognizer.process(image)
                        .addOnSuccessListener { koreanText ->
                            results.add(maskText(bitmap, koreanText, names))
                            status.text = "영문 인식 실패 이미지가 있어요. 반드시 직접 확인하세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                        .addOnFailureListener {
                            results.add(bitmap.copy(Bitmap.Config.ARGB_8888, true))
                            status.text = "OCR에 실패한 이미지가 있어요. 반드시 직접 확인하세요."
                            processNext(index + 1, names, latinRecognizer, koreanRecognizer, results)
                        }
                }
        } catch (e: Exception) {
            status.text = "이미지 처리 오류"
            latinRecognizer.close()
            koreanRecognizer.close()
        }
    }

'''
source = source[:start] + replacement + source[end:]

start = source.index("    private fun maskText(")
end = source.index("    private fun drawSticker", start)
mask = r'''    private fun maskText(bitmap: Bitmap, text: Text, names: List<String>): Bitmap {
        val output = bitmap.copy(Bitmap.Config.ARGB_8888, true)
        val canvas = Canvas(output)
        val sticker = stickerBitmap ?: return output

        // These names are always protected, even when OCR splits them into symbols.
        val protectedWords = (names + listOf("밤비", "예준", "노아", "하민", "은호", "플레이브"))
            .map { it.trim() }
            .filter { it.isNotEmpty() }
            .distinct()

        // Recognize common Korean and numeric date formats without requiring a label.
        val datePattern = Regex("(?:20\\d{2}\\s*[./년-]\\s*\\d{1,2}\\s*[./월-]\\s*\\d{1,2}\\s*일?|\\d{1,2}\\s*월\\s*\\d{1,2}\\s*일)")

        for (block in text.textBlocks) {
            for (line in block.lines) {
                data class Glyph(val value: String, val box: android.graphics.Rect, val start: Int, val end: Int)
                val glyphs = mutableListOf<Glyph>()
                val joined = StringBuilder()

                // Build one continuous text stream so names and dates still match
                // when OCR divides them into several adjacent symbols/elements.
                for (element in line.elements) {
                    for (symbol in element.symbols) {
                        val value = symbol.text
                        val box = symbol.boundingBox
                        if (box != null) {
                            val begin = joined.length
                            joined.append(value)
                            glyphs.add(Glyph(value, android.graphics.Rect(box), begin, joined.length))
                        } else {
                            joined.append(value)
                        }
                    }
                }

                val fullText = joined.toString()
                val protectedRanges = mutableListOf<IntRange>()
                for (word in protectedWords) {
                    var from = 0
                    while (from < fullText.length) {
                        val found = fullText.indexOf(word, from, ignoreCase = true)
                        if (found < 0) break
                        protectedRanges.add(found until (found + word.length))
                        from = found + word.length
                    }
                }
                val dateRanges = datePattern.findAll(fullText)
                    .map { it.range }
                    .toList()
                val hasProtectedNickname = protectedRanges.isNotEmpty()

                fun isInRanges(start: Int, end: Int, ranges: List<IntRange>): Boolean {
                    return ranges.any { range -> start <= range.last && end - 1 >= range.first }
                }

                // If a protected nickname occurs in this OCR line, hide all other
                // recognized text in that line. Otherwise, hide numeric content only.
                var pendingBox: android.graphics.Rect? = null
                fun flushMask() {
                    pendingBox?.let { drawSticker(canvas, sticker, it, output.width, output.height) }
                    pendingBox = null
                }

                for (glyph in glyphs) {
                    val isNickname = isInRanges(glyph.start, glyph.end, protectedRanges)
                    val isDate = isInRanges(glyph.start, glyph.end, dateRanges)
                    val hasDigit = glyph.value.any { it.isDigit() }
                    // Always mask the nickname itself and numeric vote values.
                    // Preserve recognized dates, even when a nickname is on the same line.
                    val shouldMask = (isNickname || hasDigit) && !isDate

                    if (shouldMask) {
                        val current = pendingBox
                        if (current == null) {
                            pendingBox = android.graphics.Rect(glyph.box)
                        } else if (kotlin.math.abs(current.centerY() - glyph.box.centerY()) <=
                            maxOf(current.height(), glyph.box.height()) &&
                            glyph.box.left <= current.right + maxOf(4, glyph.box.height() / 2)) {
                            current.union(glyph.box)
                        } else {
                            flushMask()
                            pendingBox = android.graphics.Rect(glyph.box)
                        }
                    } else {
                        flushMask()
                    }
                }
                flushMask()
            }
        }
        return output
    }

'''
source = source[:start] + mask + source[end:]
source_path.write_text(source)
print("Korean OCR and numeric masking patch applied")


# Persist nickname list locally and add a repeated diagonal watermark.
from pathlib import Path
p = Path("VoteHeartCollageAndroid/app/src/main/java/com/example/voteheart/MainActivity.kt")
s = p.read_text()

if "android.text.TextWatcher" not in s:
    s = s.replace("import android.view.Gravity", "import android.text.TextWatcher\nimport android.view.Gravity")
if "java.text.SimpleDateFormat" not in s:
    s = s.replace("import java.util.Locale", "import java.text.SimpleDateFormat\nimport java.util.Date\nimport java.util.Locale")

old = """        buildScreen()
    }

    private fun buildScreen()"""
new = """        buildScreen()
        val prefs = getSharedPreferences("voteheart_local_settings", MODE_PRIVATE)
        nicknameInput.setText(prefs.getString("saved_nicknames", "") ?: "")
        nicknameInput.addTextChangedListener(object : TextWatcher {
            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {
                prefs.edit().putString("saved_nicknames", s?.toString().orEmpty()).apply()
            }
            override fun afterTextChanged(s: android.text.Editable?) {}
        })
    }

    private fun buildScreen()"""
if old not in s:
    raise SystemExit("onCreate insertion point not found")
s = s.replace(old, new, 1)

s = s.replace(
    '        val footer = if (watermark.isNotBlank()) 64 else 0',
    '        val footer = 0',
    1
)

old_watermark = """        if (watermark.isNotBlank()) {
            val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.DKGRAY
                textSize = 28f
                typeface = Typeface.create("sans-serif-medium", Typeface.BOLD)
                textAlign = Paint.Align.CENTER
            }
            canvas.drawText(watermark, width / 2f, height - 24f, paint)
        }"""
new_watermark = """        // Add the creation date to the user's phrase, then tile it diagonally
        // across the whole collage at 70% opacity.
        val dateStamp = SimpleDateFormat("yyMMdd", Locale.KOREA).format(Date())
        val watermarkText = listOf(dateStamp, watermark.trim())
            .filter { it.isNotBlank() }
            .joinToString(" ")
        if (watermarkText.isNotBlank()) {
            val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
                color = Color.DKGRAY
                alpha = (255 * 0.70f).toInt()
                textSize = 28f
                typeface = Typeface.create("sans-serif-medium", Typeface.BOLD)
                textAlign = Paint.Align.LEFT
            }
            val stepX = (paint.measureText(watermarkText) + 110f).coerceAtLeast(240f)
            val stepY = 145f
            canvas.save()
            canvas.rotate(-25f, width / 2f, height / 2f)
            var y = -height.toFloat()
            while (y < height * 2f) {
                var x = -width.toFloat()
                while (x < width * 2f) {
                    canvas.drawText(watermarkText, x, y, paint)
                    x += stepX
                }
                y += stepY
            }
            canvas.restore()
        }"""
if old_watermark not in s:
    raise SystemExit("watermark drawing block not found")
s = s.replace(old_watermark, new_watermark, 1)
p.write_text(s)
print("Local nickname persistence and diagonal watermark patch applied")


# Use a fresh package ID so this build installs as a separate app, not an update.
from pathlib import Path
gp = Path("VoteHeartCollageAndroid/app/build.gradle.kts")
gs = gp.read_text()
import re
gs, changed = re.subn(r'applicationId\s*=\s*"[^"]+"', 'applicationId = "com.voteheart.collage.fresh20261213"', gs, count=1)
if changed != 1:
    raise SystemExit("applicationId not found or ambiguous; refusing to build")
gp.write_text(gs)
print("Fresh-install package ID configured")
