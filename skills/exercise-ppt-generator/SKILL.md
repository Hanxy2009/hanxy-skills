---
name: exercise-ppt-generator
description: "英语教学设计练习题PPT生成器。根据教材章节内容，自动生成包含选择题、判断题、案例分析题、教学设计评析题的可编辑PPT课件。支持16:9画幅，深蓝学术风格，每题独立成页，文字可编辑，字号大易于阅读。"
---

# 练习题PPT生成器 (Exercise PPT Generator)

## 技能概述

本技能用于根据教材章节的重点内容，自动生成标准化的练习题PPT课件。每章包含选择题、判断题、案例分析题、教学设计评析题等多种题型，所有文字均可编辑，适合课堂教学使用。

## 适用场景

- 需要为英语教学设计课程生成章节练习题
- 需要可编辑的PPT格式练习题课件
- 课堂互动答题、复习课、习题讲解
- 每道题独立一页，便于逐题展示

## 输出规格要求

### PPT格式规范

| 项目 | 规范 |
|------|------|
| 画幅 | 16:9 宽屏 |
| 设计风格 | 深蓝学术风（深蓝+金色+墨绿配色） |
| 字体 | 标题：宋体（衬线），正文：微软雅黑 |
| 文字可编辑 | 全部文字均可直接编辑修改 |
| 每页题数 | 一题一页（一屏一道题） |
| 答案显示 | 题目与答案同页，教师可通过动画控制显示时机 |

### 题型与结构

每章包含以下题型：

1. **选择题** × 5 — 含题目、A/B/C/D选项、答案、详细解析
2. **判断题** × 5 — 含题目、✓正确/✗错误选项、答案、详细解析
3. **案例分析题** × 1 — 师生对话模式案例 + 3个思考问题 + 参考答案要点
4. **教学设计评析题** × 1 — 完整教学设计案例（教材分析、学情分析、教学目标、教学活动、评价活动）+ 评析改进任务 + 参考答案（优点/不足/改进方向三列）

### 幻灯片结构

总幻灯片数 = 2（封面+目录） + N×(1章节分隔 + 5选择 + 5判断 + 2案例 + 2设计评析) + 1结束页

5章内容约78张幻灯片。

---

## 工作流程

### 第一步：提取教材内容

1. 使用 PDF 提取工具（pdfplumber）定位目标章节
2. 先找到目录页，确认各章起始页码
3. 提取每章核心知识点

**常见问题 & 解决方案**：

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| OCR文字识别错误 | PDF是扫描版，OCR质量参差不齐 | 提取后人工校对关键术语；使用上下文推断识别错字 |
| 页码偏移 | 目录页码与实际页码有偏差 | 多提取几页进行验证，找到正确起始位置 |
| PowerShell编码问题 | 中文输出乱码 | 使用Python脚本而非Shell命令提取 |

### 第二步：设计习题内容

根据每章重点设计四类题型：

#### 选择题设计要点
- 题干明确，不出现歧义
- 4个选项有迷惑性，正确答案唯一
- 解析说明正确选项的理由，同时指出错误选项的问题
- 覆盖本章核心概念、教学模式、代表人物、教学原则等

#### 判断题设计要点
- 表述简洁，考点明确
- 错误项的"错误点清晰，不模糊
- 解析说明正确/错误的具体原因
- 覆盖易混淆概念和常见误区

#### 案例分析题设计要点
- 采用师生对话的课堂互动模式
- 案例真实可信，贴近教学实际
- 3个问题由浅入深：现象描述 → 原因分析 → 改进建议
- 参考答案分要点列出，便于课堂讨论

#### 教学设计评析题设计要点
- 案例包含完整五要素：教材分析、学情分析、教学目标、教学活动、评价活动
- 案例有优点也有不足，便于评析有话可说
- 参考答案从三方面展开：优点分析、不足之处、改进方向
- 改进建议具体可操作，不是空泛的表述

### 第三步：生成PPT

使用 pptxgenjs (Node.js) 生成PPT。

**必须的前置条件**：
- Node.js 环境
- npm install pptxgenjs

**核心架构**：
1. 数据层：章节数据独立为JS对象（章节信息、题目、答案、解析）
2. 渲染层：各类幻灯片生成函数（封面、目录、章节分隔、选择题、判断题等）
3. 主流程：按顺序生成所有幻灯片

**关键技术点**：

1. **容器系统 (Container System)**
   - 解决嵌套shape内添加元素的问题
   - 统一管理元素层级关系（子元素坐标相对父元素）
   - 自动文本溢出保护

   ```javascript
   function setupContainerSystem(pres) {
     // 重写addSlide，返回虚拟slide对象
     // 虚拟slide有addShape/addText/addImage等方法
     // 每个shape也是虚拟节点，支持嵌套添加
     // render()时递归展平所有节点
   }
   ```

2. **幻灯片尺寸常量**
   ```javascript
   const SLIDE_W = 10;      // inches
   const SLIDE_H = 5.625;
   const MARGIN = 0.5;
   const CONTENT_X = MARGIN;
   const CONTENT_Y = MARGIN;
   const CONTENT_W = SLIDE_W - 2 * MARGIN;
   const CONTENT_H = SLIDE_H - 2 * MARGIN;
   ```

3. **配色方案 (深蓝学术风)**
   ```javascript
   const COLORS = {
     primary: '1E2A5E',   // 深蓝 - 主色
     secondary: '2E4A8F', // 中蓝 - 辅助
     accent: 'C9A227',      // 金色 - 强调
     accent2: '4A7C59',       // 墨绿 - 正确/答案
     danger: 'B85042',       // 赭石 - 错误
     warn: 'D4892B',         // 琥珀 - 案例/警示
     purple: '6B4E9E',         // 紫色 - 判断/设计评析
     bgLight: 'F5F3EE',      // 米白 - 内容页背景
     cardBg: 'FFFFFF',         // 白色 - 卡片背景
   };
   ```

4. **每类幻灯片的生成函数**
   - `createCoverSlide()` - 封面页
   - `createTocSlide()` - 目录页
   - `createChapterDivider()` - 章节分隔页
   - `createMCQSlide()` - 选择题页
   - `createTFQSlide()` - 判断题页
   - `createCaseQuestionSlide()` - 案例分析题（题目页）
   - `createCaseAnswerSlide()` - 案例分析题（答案页）
   - `createDesignCaseSlide()` - 教学设计评析（案例页）
   - `createDesignAnswerSlide()` - 教学设计评析（答案页）
   - `createClosingSlide()` - 结束页

### 第四步：质量验证

生成后必须进行QA检查：

1. **布局检查**
   - 幻灯片数量是否正确
   - 宽高比是否为16:9
   - 是否有空白幻灯片
   - 元素是否溢出边界

2. **内容检查**
   - 所有题目是否完整
   - 答案是否正确
   - 章节顺序是否正确
   - 文字是否有明显错误

3. **八条偏好机检（V5 管线 2026-12-06，`scripts/ppt_machine_check.py`）**

```bash
python scripts/ppt_machine_check.py output.pptx
```

| # | 偏好 | 检查方式 |
|---|---|---|
| 1 | 16:9 | EMU 尺寸 == 12192000×6858000（P0） |
| 2 | 文本可编辑 | 全页图片无文本对象 → 疑似文字截图（P1） |
| 3 | 互动元素 | 题目页 p:timing 动画序列存在性（P1） |
| 4 | 每页一题 | 题号/选项样式启发式统计 |
| 5 | 题目→答案顺序动画 | 题目页无动画序列列 WARN |
| 6 | 大字号 | 任意 run <14pt 计数（P1，题干 18-20pt/选项 15-16pt 为目标） |
| 7 | 学术风格 | 深蓝学术配色为模板默认，半自动（人工确认） |
| 8 | 答案解析附页 | 结构统计（题型函数保证） |

机检 `PASS(P0=0)` 只是 S3 关：审美与教学设计仍需 opus-5.5 终审（S5），答案正确性需双模型一致率 100%（题目双评）。

**验证脚本模板**：
```python
from pptx import Presentation

prs = Presentation('output.pptx')
print(f'幻灯片总数: {len(prs.slides)}')
print(f'宽高比: {prs.slide_width / prs.slide_height:.3f}')

# 检查空白幻灯片
for i, slide in enumerate(prs.slides):
    has_text = any(
        shape.has_text_frame and shape.text_frame.text.strip()
        for shape in slide.shapes
    )
    if not has_text:
        print(f'WARNING: Slide {i+1} 空白')
```

---

## 常见问题与解决方案

### 问题1：slide.render() is not a function

**原因**：没有正确设置容器系统，直接调用了原生addSlide

**解决方案**：在创建pres后立即调用 `setupContainerSystem(pres)`，该函数重写了addSlide方法，返回带有render()方法的虚拟slide对象。

```javascript
// 错误
const pres = new PptxGenJS();
const slide = pres.addSlide(); // 返回原生slide，没有render方法
slide.render(); // 报错

// 正确
const pres = new PptxGenJS();
setupContainerSystem(pres); // 必须先调用！
const slide = pres.addSlide(); // 返回虚拟slide，有render方法
slide.render(); // 正常
```

### 问题2：circle.addText is not a function

**原因**：嵌套的shape节点缺少addText等方法

**解决方案**：确保createNode函数中为每个节点都添加了addShape、addText、addImage方法。所有节点（无论类型）都应该支持嵌套添加子元素。

### 问题3：颜色警告 "" is not a valid scheme color

**原因**：某处颜色值为空字符串

**解决方案**：检查所有fill.color和line.color属性，确保颜色值是有效的6位十六进制颜色代码。常见遗漏点：形状边框颜色未设置时默认为空。

### 问题4：PowerShell中文输出乱码

**原因**：PowerShell默认编码不支持中文

**解决方案**：将Python代码写入文件后执行，而不是在命令行中直接写Python代码。

### 问题5：文字溢出幻灯片

**原因**：文本内容太长，超出文本框范围

**解决方案**：
1. 使用容器系统的 `fit: "shrink"` 自动缩小字体（默认已启用）
2. 控制题目文字长度，题干过长时分行显示
3. 设置 `autoFit: false, fit: "none"` 允许换行（用于多行文本）
4. 合理分配各元素的高度，预留足够空间

### 问题6：npm install 失败

**原因**：网络问题或镜像源不可用

**解决方案**：
```bash
# 使用淘宝镜像
npm install pptxgenjs --registry=https://registry.npmmirror.com
```

---

## 代码模板

### 基础模板结构

```
project/
├── ch6_10_data.js          # 章节数据（5章完整题目数据）
├── generate_ppt.js        # 主生成脚本
└── output.pptx                # 输出文件
```

### 数据结构模板

```javascript
const chapters = [
  {
    id: 6, cnNum: '六', title: '语法教学设计',
    subtitle: 'Chapter 6: ...',
    mcqs: [
      { q: '题目', options: ['A','B','C','D'], answer: 0, explanation: '解析' }
    ],
    tfqs: [
      { q: '题目', answer: true, explanation: '解析' }
    ],
    caseStudy: {
      title: '课堂教学情景案例分析',
      context: '案例背景...',
      questions: ['问题1', '问题2', '问题3'],
      answerPoints: ['答案1', '答案2', '答案3']
    },
    designCase: {
      title: '教学设计案例评析与改进',
      caseTitle: '案例名称',
      sections: [
        { label: '教材分析', content: '...' },
        { label: '学情分析', content: '...' },
        { label: '教学目标', content: '...' },
        { label: '教学活动', content: '...' },
        { label: '评价活动', content: '...' }
      ],
      questions: ['问题1', '问题2', '问题3'],
      answerPoints: ['优点...', '不足...', '改进...']
    }
  }
];
```

### 主函数调用方式

```javascript
const PptxGenJS = require('pptxgenjs');
const { chapters, COLORS, FONTS, ..., setupContainerSystem } = require('./data.js');

function generatePPT() {
  const pres = new PptxGenJS();
  pres.layout = 'LAYOUT_16x9';
  setupContainerSystem(pres);
  
  // 计算总页数
  let total = 2 + chapters.length * 13 + 1;
  
  let current = 0;
  const totalInfo = { current: 0, total };
  
  createCoverSlide(pres);
  current++;
  
  createTocSlide(pres);
  current++;
  
  chapters.forEach(ch => {
    createChapterDivider(pres, chapter);
    current++;
    
    chapter.mcqs.forEach((mcq, i) => {
      totalInfo.current = current + 1;
      createMCQSlide(pres, chapter, mcq, i, totalInfo);
      current++;
    });
    
    // ... 其他题型
  });
  
  createClosingSlide(pres);
  
  pres.writeFile({ fileName: 'output.pptx' });
}
```

---

## 注意事项

1. **每题独立一页原则**：确保一道题占一张幻灯片，便于课堂逐题展示
2. **答案同页但可控制**：答案和题目在同一页，教师在PowerPoint中添加"出现"动画即可控制先后显示
3. **字号要大**：题目文字18-20pt，选项15-16pt，保证后排学生能看清
4. **学术风格**：深蓝+金色配色，衬线字体标题，体现学术感
5. **文字均可编辑**：所有文字都是text对象，不是图片
6. **16:9画幅**：必须设置 pres.layout = 'LAYOUT_16x9'
7. **每页必须调用slide.render()**：容器系统需要render来展平虚拟节点