---
name: "ppt-content-preserving-redesign26.8.2"
description: "在不改变PPT内容的前提下重新设计课件，包括视觉改版、加动效、调字号、16:9适配和QA检查。当用户要求保持内容不变重新设计PPT、改版课件、美化幻灯片时调用。"
---

# PPT 内容保持式重设计技能

## 概述

本技能用于在**完全不改变PPT内容**的前提下，对课件进行视觉重新设计，包括：配色方案优化、字体字号调整、版式重构、幻灯片切换动效添加、画幅适配（如4:3转16:9）、以及全面的质量检查。

## 触发条件

当用户提出以下类型的需求时调用本技能：
- "在不改变内容的前提下重新设计课件/PPT"
- "保持内容不变，美化PPT"
- "给PPT加动效、加大字号、改成16:9"
- "重新设计课件，要有设计感和学术性"
- "改版幻灯片，解决重叠问题"

## 工作流程总览

```
1. 资源提取 → 2. 方案设计 → 3. 代码生成 → 4. 动效添加 → 5. QA检查
```

---

## 第一步：环境准备与资源提取

### 工具安装

```bash
# Node.js 端 - 用于生成PPT
npm install pptxgenjs

# Python 端 - 用于资源提取和后处理
pip install python-pptx lxml
```

> **注意**：pptxgenjs 是核心生成工具，支持容器系统（Virtual Nodes）用于复杂布局管理。python-pptx 用于后处理（添加过渡动效、QA检查）。

### 原始资源提取

使用 python-pptx 从原始PPT中提取所有图片资源：

```python
from pptx import Presentation
import os

def extract_images(ppt_path, output_dir):
    prs = Presentation(ppt_path)
    os.makedirs(output_dir, exist_ok=True)
    img_count = 0
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.shape_type == 13:  # Picture
                img_count += 1
                image = shape.image
                img_path = os.path.join(output_dir, f"image{img_count}.{image.ext}")
                with open(img_path, 'wb') as f:
                    f.write(image.blob)
    return img_count
```

### 内容提取与清点

提取所有文本内容，建立内容清单，确保重设计后不丢失任何内容：

```python
def extract_content(ppt_path):
    prs = Presentation(ppt_path)
    content = []
    for i, slide in enumerate(prs.slides):
        slide_content = {"slide_num": i+1, "texts": [], "images": 0}
        for shape in slide.shapes:
            if shape.has_text_frame:
                slide_content["texts"].append(shape.text_frame.text)
            if shape.shape_type == 13:
                slide_content["images"] += 1
        content.append(slide_content)
    return content
```

---

## 第二步：视觉方案设计

### 设计原则

| 原则 | 说明 |
|------|------|
| **内容优先** | 所有设计调整不能删减、修改原始内容 |
| **可读性** | 正文字号不小于11pt，标题字号16-30pt，封面标题40-60pt |
| **一致性** | 统一的配色、字体、间距、卡片圆角风格 |
| **学术感** | 低饱和度配色、经典衬线字体作标题、留白充足 |

### 配色方案（学术主题示例）

```javascript
const COLORS = {
  background: "F5F7FA",      // 浅灰背景
  heading: "1A2B3C",         // 深蓝标题
  text: "2C3E50",            // 深灰正文
  textLight: "5A6B7C",       // 浅灰辅助文字
  cardBg: "FFFFFF",          // 白色卡片
  border: "D0D5DD",          // 边框色
  white: "FFFFFF",
  
  // 各理论主题色（用于章节标识）
  theory1: "2E7D8A",         // 行为主义 - 深青
  theory2: "A07D0E",         // 认知主义 - 暗金
  theory3: "C9A227",         // 建构主义 - 金黄
  theory4: "B8651A",         // 社会文化 - 暖橙
  
  // 背景色变体
  theoryBg1: "E8F4F6",       // 行为主义背景
  theoryBg2: "FDF8E8",       // 认知主义背景
  theoryBg3: "FEF9E7",       // 建构主义背景
  theoryBg4: "FFF3E6",       // 社会文化背景
};
```

### 字体规范

```
英文标题：Georgia 或 Times New Roman（衬线体，学术感）
英文正文：Calibri 或 Arial（无衬线，清晰易读）
中文标题：SimSun（宋体）或 SimHei（黑体）
中文正文：SimSun（宋体）
```

### 版式规范（16:9画幅）

```
画布尺寸：10" × 5.625"（16:9）
安全边距：左右各 0.5"，上下各 0.3"
内容区域：9.0" 宽 × 5.0" 高

常用布局：
- 左侧章节色条 + 顶部标题区 + 中部内容区 + 底部页码
- 左右分栏（图文并排、要点对比）
- 三卡片并列（要点展示）
- 中央聚焦（过渡页、结论页）
```

---

## 第三步：PPT生成（pptxgenjs）

### 基础架构

```javascript
const PptxGenJS = require("pptxgenjs");
const pres = new PptxGenJS();
pres.layout = "LAYOUT_WIDE";  // 16:9

// 全局常量
const SLIDE_W = 10.0;
const SLIDE_H = 5.625;
const CONTENT_X = 0.5;
const CONTENT_Y = 0.3;
const CONTENT_W = 9.0;
const CONTENT_H = 5.0;
const CENTER_X = SLIDE_W / 2;
```

### 容器系统（Virtual Nodes）

pptxgenjs 没有原生容器，但可以通过封装实现虚拟容器，用于管理卡片内的元素定位：

```javascript
// 虚拟容器 - 卡片
function addCard(slide, x, y, w, h, options = {}) {
  const fill = options.fill || "FFFFFF";
  const border = options.border || null;
  const borderWidth = options.borderWidth || 0;
  const radius = options.radius || 0;
  
  // 绘制卡片背景
  if (radius > 0) {
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: x, y: y, w: w, h: h,
      fill: { color: fill },
      line: border ? { color: border, width: borderWidth } : { color: fill, width: 0 },
      rectRadius: radius
    });
  } else {
    slide.addShape(pres.shapes.RECTANGLE, {
      x: x, y: y, w: w, h: h,
      fill: { color: fill },
      line: border ? { color: border, width: borderWidth } : { color: fill, width: 0 }
    });
  }
  
  // 返回虚拟容器对象
  return {
    slide: slide,
    baseX: x,
    baseY: y,
    width: w,
    height: h,
    
    addText: function(text, opts) {
      const newOpts = Object.assign({}, opts);
      newOpts.x = (opts.x || 0) + this.baseX;
      newOpts.y = (opts.y || 0) + this.baseY;
      this.slide.addText(text, newOpts);
    },
    
    addImage: function(opts) {
      const newOpts = Object.assign({}, opts);
      newOpts.x = (opts.x || 0) + this.baseX;
      newOpts.y = (opts.y || 0) + this.baseY;
      this.slide.addImage(newOpts);
    },
    
    addShape: function(shapeType, opts) {
      const newOpts = Object.assign({}, opts);
      newOpts.x = (opts.x || 0) + this.baseX;
      newOpts.y = (opts.y || 0) + this.baseY;
      this.slide.addShape(shapeType, newOpts);
    }
  };
}
```

### 通用辅助函数

```javascript
// 添加左侧色条装饰
function addLeftAccent(slide, width, height, color) {
  slide.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 0, w: width, h: SLIDE_H,
    fill: { color: color },
    line: { color: color, width: 0 }
  });
}

// 添加章节指示器（右上角）
function addSectionIndicator(slide, text, color) {
  slide.addText(text, {
    x: SLIDE_W - 3.5, y: 0.2, w: 3.0, h: 0.3,
    fontSize: 10, bold: true, color: color,
    fontFace: "Georgia", align: "right", charSpacing: 2
  });
}

// 添加页码
function addPageNumber(slide, num) {
  slide.addText(num + " / 25", {
    x: SLIDE_W - 1.2, y: SLIDE_H - 0.35, w: 0.8, h: 0.25,
    fontSize: 10, color: COLORS.textLight,
    fontFace: "Calibri", align: "right"
  });
}

// 添加幻灯片标题
function addSlideTitle(slide, enTitle, cnTitle) {
  slide.addText(enTitle, {
    x: CONTENT_X + 0.3, y: 0.55, w: 6, h: 0.5,
    fontSize: 26, bold: true, color: COLORS.heading,
    fontFace: "Georgia", charSpacing: 1
  });
  if (cnTitle) {
    slide.addText(cnTitle, {
      x: CONTENT_X + 0.3, y: 1.1, w: 6, h: 0.4,
      fontSize: 16, bold: true, color: COLORS.text,
      fontFace: "SimSun", charSpacing: 4
    });
  }
  // 标题下划线
  slide.addShape(pres.shapes.RECTANGLE, {
    x: CONTENT_X + 0.3, y: 1.6, w: 0.8, h: 0.04,
    fill: { color: COLORS.accent },
    line: { color: COLORS.accent, width: 0 }
  });
}

// 添加项目符号列表
function addBulletList(slide, items, x, y, w, h, options = {}) {
  const fontSize = options.fontSize || 14;
  const bulletColor = options.bulletColor || COLORS.accent;
  const textColor = options.textColor || COLORS.text;
  const lineSpacing = options.lineSpacing || 22;
  
  items.forEach((item, i) => {
    // 圆点
    slide.addShape(pres.shapes.OVAL, {
      x: x, y: y + i * lineSpacing / 72 + 0.06, w: 0.08, h: 0.08,
      fill: { color: bulletColor },
      line: { color: bulletColor, width: 0 }
    });
    // 文本
    slide.addText(item, {
      x: x + 0.2, y: y + i * lineSpacing / 72, w: w - 0.2, h: 0.3,
      fontSize: fontSize, color: textColor,
      fontFace: "Calibri", valign: "middle", fit: "shrink"
    });
  });
}
```

### 幻灯片生成函数模板

每个幻灯片对应一个函数，便于模块化管理和调试：

```javascript
function createSlide1() {
  const slide = pres.addSlide();
  slide.background = { color: COLORS.background };
  
  // ... 具体内容 ...
  
  slide.render();  // 重要：pptxgenjs 容器系统需要调用 render()
}

// 批量生成
for (let i = 1; i <= 25; i++) {
  const fn = global[`createSlide${i}`];
  if (fn) fn();
}

pres.writeFile({ fileName: "output.pptx" })
  .then(() => console.log("Done!"))
  .catch(err => console.error(err));
```

### 模块化策略（推荐）

当幻灯片数量较多（>15页）时，将代码分成多个模块避免单文件过大：

```
ppt_part1.js  // 基础架构 + 幻灯片 1-8
ppt_part2.js  // 幻灯片 9-16
ppt_part3.js  // 幻灯片 17-25
```

每个模块独立导出函数，最后用Python脚本合并（避免Node.js模块系统的复杂性）：

```python
# 提取各part中的幻灯片函数并合并到最终文件中
def extract_slide_functions(content, start_num, end_num):
    functions = []
    for n in range(start_num, end_num + 1):
        start_marker = f'function createSlide{n}() {{'
        start_idx = content.find(start_marker)
        if start_idx == -1:
            continue
        # 找匹配的右大括号
        brace_count = 0
        i = start_idx
        while i < len(content):
            if content[i] == '{':
                brace_count += 1
            elif content[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    end_idx = i + 1
                    break
            i += 1
        functions.append(content[start_idx:end_idx])
    return functions
```

---

## 第四步：幻灯片切换动效

### 重要：pptxgenjs 不支持 transition API

pptxgenjs 没有内置的幻灯片过渡动效API。需要在生成PPT后，用 python-pptx 通过XML操作添加动效：

```python
from pptx import Presentation
from lxml import etree

def add_transition(slide, trans_type, speed="med"):
    """
    trans_type: fade, push, wipe, split, uncover, cover
    speed: slow, med, fast
    """
    nsmap = {
        'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    }
    
    # 移除已有过渡
    for existing in slide._element.findall('.//p:transition', nsmap):
        existing.getparent().remove(existing)
    
    # 创建过渡元素
    transition = etree.SubElement(
        slide._element,
        '{http://schemas.openxmlformats.org/presentationml/2006/main}transition'
    )
    transition.set('spd', speed)
    
    # 添加过渡类型
    if trans_type == "fade":
        fade = etree.SubElement(transition, '{http://schemas.openxmlformats.org/presentationml/2006/main}fade')
        fade.set('thruBlk', '0')
    elif trans_type == "push":
        push = etree.SubElement(transition, '{http://schemas.openxmlformats.org/presentationml/2006/main}push')
        push.set('dir', 'l')  # left direction
    # ... 其他类型类似
    
    return True

# 为所有幻灯片添加动效
prs = Presentation("output.pptx")
for i, slide in enumerate(prs.slides):
    if i == 0:
        continue  # 封面无动效
    trans_type = "fade" if i % 2 == 0 else "push"
    add_transition(slide, trans_type)
prs.save("output_with_transitions.pptx")
```

### 动效设计建议

| 场景 | 推荐动效 | 说明 |
|------|----------|------|
| 封面 → 目录 | fade | 柔和开场 |
| 章节内页面切换 | fade / push 交替 | 保持节奏，不单调 |
| 新章节开始页 | push | 暗示进入新板块 |
| 过渡/间隔页 | fade | 舒缓节奏 |
| 总结页 | fade | 稳重收尾 |

---

## 第五步：QA 全面检查

### 检查清单

```
□ 画幅比例：是否为 16:9（1.7778）
□ 边界检查：所有形状是否都在幻灯片范围内
□ 内容完整性：所有原始文本是否都在
□ 图片完整性：所有原始图片是否都在
□ 字号检查：正文是否≥11pt，标题是否清晰
□ 动效检查：过渡动效是否已添加
□ 页码检查：页码是否连续正确
□ 一致性：配色、字体、间距是否统一
```

### 自动化检查脚本

```python
from pptx import Presentation
from lxml import etree

def qa_check(ppt_path):
    prs = Presentation(ppt_path)
    
    # 1. 画幅检查
    ratio = prs.slide_width / prs.slide_height
    print(f"画幅比例: {ratio:.4f} (16:9 = 1.7778) {'✓' if abs(ratio - 1.7778) < 0.01 else '✗'}")
    
    # 2. 边界检查
    overflow_slides = []
    for i, slide in enumerate(prs.slides):
        for shape in slide.shapes:
            try:
                if (shape.left < 0 or shape.top < 0 or
                    shape.left + shape.width > prs.slide_width or
                    shape.top + shape.height > prs.slide_height):
                    overflow_slides.append(i+1)
                    break
            except:
                pass
    print(f"边界溢出: {len(overflow_slides)} 页 {'✓' if not overflow_slides else '✗ ' + str(overflow_slides)}")
    
    # 3. 字号检查
    min_font = 999
    for slide in prs.slides:
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    for run in para.runs:
                        if run.font.size and run.font.size.pt < min_font:
                            min_font = run.font.size.pt
    print(f"最小字号: {min_font}pt {'✓' if min_font >= 10 else '✗'}")
    
    # 4. 动效检查
    trans_count = 0
    for slide in prs.slides:
        xml_str = etree.tostring(slide._element, encoding='unicode')
        if 'transition' in xml_str:
            trans_count += 1
    print(f"过渡动效: {trans_count}/{len(prs.slides)} 页")
    
    # 5. 总页数
    print(f"总页数: {len(prs.slides)}")
```

---

## 常见问题与解决方案

### 问题1：pptxgenjs 中文本换行/溢出

**现象**：文本超出边界或被截断。

**解决方案**：
- 使用 `fit: "shrink"` 参数让文本自动缩小适应区域
- 预估文本长度，合理设置区域宽度
- 中英混合文本需要更宽的区域
- 使用 `valign: "middle"` 垂直居中避免顶部裁切

```javascript
slide.addText(text, {
  x: x, y: y, w: w, h: h,
  fontSize: 14,
  fit: "shrink",    // 自动缩小适应
  valign: "middle",  // 垂直居中
  lineSpacingMultiple: 1.4  // 行间距倍数
});
```

### 问题2：颜色透明度不生效

**现象**：使用8位hex颜色（如 `"2E7D8A60"`）时，警告 "not a valid scheme color"。

**原因**：pptxgenjs 只支持6位RGB颜色，不支持透明度后缀。

**解决方案**：
- 使用纯6位颜色
- 如果需要半透明效果，用形状叠加代替
- 或在生成后用 python-pptx 修改XML添加透明度

### 问题3：JavaScript 语法错误指向错误行号

**现象**：`node --check` 报告的行号与实际不符。

**原因**：中文字符可能影响行号计算，或者错误位置实际上在之前的函数中。

**排查方法**：
1. 用Python脚本检查括号匹配：
```python
def check_brackets(filename):
    with open(filename, 'r', encoding='utf-8') as f:
        content = f.read()
    paren = brace = bracket = 0
    in_str = False
    str_char = None
    for i, ch in enumerate(content):
        if in_str:
            if ch == '\\':
                continue
            if ch == str_char:
                in_str = False
        else:
            if ch in ('"', "'"):
                in_str = True
                str_char = ch
            elif ch == '(': paren += 1
            elif ch == ')': paren -= 1
            elif ch == '{': brace += 1
            elif ch == '}': brace -= 1
            elif ch == '[': bracket += 1
            elif ch == ']': bracket -= 1
    print(f'paren={paren} brace={brace} bracket={bracket}')
```
2. 将代码分成多个part，逐个验证语法
3. 从能工作的part开始，逐步添加新函数

### 问题4：布局元素超出幻灯片边界

**现象**：QA检查发现某些形状位置在幻灯片外。

**排查方法**：
```python
# 定位具体溢出的形状
for i, slide in enumerate(prs.slides):
    for j, shape in enumerate(slide.shapes):
        if shape.left + shape.width > prs.slide_width:
            print(f"Slide {i+1}, Shape {j}: right overflow")
            print(f"  pos: {shape.left/914400:.2f}, {shape.top/914400:.2f}")
            print(f"  size: {shape.width/914400:.2f} x {shape.height/914400:.2f}")
```

**常见原因**：
- 右侧内容区计算错误（忘记减去左边距）
- 卡片内元素的相对坐标计算错误
- ZPD等多层垂直布局总高度超限

**解决方案**：
- 统一使用 `CONTENT_X`、`CONTENT_W` 等常量
- 垂直布局前先计算总高度：`total = layerH * n + gap * (n-1)`
- 确保 `startY + total < CONTENT_H + CONTENT_Y`

### 问题5：容器系统中 slide.render() 缺失

**现象**：使用虚拟容器后，部分元素不显示。

**原因**：pptxgenjs 容器系统需要在幻灯片内容添加完成后调用 `slide.render()` 来渲染虚拟节点。

**解决方案**：每个 `createSlideN()` 函数末尾必须调用 `slide.render()`。

### 问题6：图片路径问题

**现象**：图片加载失败或找不到。

**解决方案**：
- 使用绝对路径，避免相对路径歧义
- Windows路径用正斜杠 `/` 或双反斜杠 `\\`
- 在脚本开头统一定义图片路径常量：
```javascript
const IMG_DIR = "c:/work/extracted_images/";
const IMG = {
  pavlov: IMG_DIR + "image1.jpeg",
  skinner: IMG_DIR + "image2.jpeg",
  // ...
};
```

---

## 完整执行步骤（速查表）

```bash
# 1. 安装依赖
npm install pptxgenjs
pip install python-pptx lxml

# 2. 提取原始资源
python extract_images.py
python extract_content.py

# 3. 编写生成脚本（或分part）
#  - ppt_part1.js (基础架构 + 幻灯片1-8)
#  - ppt_part2.js (幻灯片9-16)  
#  - ppt_part3.js (幻灯片17-25)

# 4. 验证每个part的语法
node --check ppt_part1.js
node --check ppt_part2.js
node --check ppt_part3.js

# 5. 合并并生成PPT
python build_final.py     # 合并各part
node final_generate.js    # 生成PPT

# 6. 添加过渡动效
python add_transitions.py

# 7. QA检查
python qa_check.py

# 8. 如有问题，修复后重新生成
```

---

## 设计模板速查

### 封面页
- 大标题（40-60pt）+ 副标题（20-26pt）
- 底部装饰线条或色块
- 无页码

### 目录页
- 2×2 或 4×1 章节卡片布局
- 每个卡片有色块编号和中英文标题
- 章节对应主题色标识

### 理论介绍页
- 左侧色条 + 章节指示器
- 标题区（英文主标题 + 中文副标题 + 装饰线）
- 左侧要点列表 + 右侧人物图片
- 底部页码

### 概念图解页
- 中央可视化图形（流程图、层级图、对比图）
- 标注文字配合箭头
- 配色与章节主题色一致

### 对比表格页
- 表头使用深色背景 + 白色文字
- 隔行变色提高可读性
- 表格边框细且淡

### 过渡页
- 大字号章节标题
- 简约设计，留白充足
- 起到"呼吸"作用

### 结尾页
- 感谢语（30-40pt）
- 联系方式或课程信息
- 简洁有力