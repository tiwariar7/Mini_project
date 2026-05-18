const fs = require('fs');
const path = require('path');
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType,
  ImageRun, Table, TableRow, TableCell, PageNumber, PageBreak,
  Header, Footer, BorderStyle, WidthType, ShadingType,
  NumberFormat, TabStopPosition, TabStopType, convertInchesToTwip,
  PageBorderDisplay, PageBorderOffsetFrom, PageBorderZOrder
} = require('docx');
const marked = require('marked');

// Constants for styling
const FONT = "Times New Roman";
const BODY_SIZE = 24;    // 12pt in half-points
const CHAPTER_HEADING_SIZE = 32; // 16pt Bold UPPERCASE
const SECTION_HEADING_SIZE = 28; // 14pt Bold
const SUBSECTION_HEADING_SIZE = 26; // 13pt Bold
const SUBSUBSECTION_HEADING_SIZE = 24; // 12pt Bold
const CODE_SIZE = 20;    // 10pt
const CAPTION_SIZE = 22; // 11pt Bold
const LINE_SPACING = 360; // 1.5 spacing
const SINGLE_SPACING = 240;
const INDENT = 720; // 0.5 inch in twips

// Margins in twips (1mm = 56.7 twips)
const MARGIN_TOP = 1417;   // 25mm
const MARGIN_BOTTOM = 1417; // 25mm
const MARGIN_LEFT = 1701;   // 30mm
const MARGIN_RIGHT = 1134;  // 20mm

const pageBorder = {
    display: PageBorderDisplay.ALL_PAGES,
    offsetFrom: PageBorderOffsetFrom.TEXT,
    zOrder: PageBorderZOrder.FRONT,
    top: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 24 },
    bottom: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 24 },
    left: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 24 },
    right: { style: BorderStyle.SINGLE, size: 6, color: "000000", space: 24 },
};

function getImageDimensions(imgPath) {
  try {
    const data = fs.readFileSync(imgPath);
    // Simple PNG dimension reader
    if (data.length > 24 && data[0] === 0x89 && data[1] === 0x50 && data[2] === 0x4E && data[3] === 0x47) {
      const width = data.readUInt32BE(16);
      const height = data.readUInt32BE(20);
      const MAX_WIDTH = 450;
      if (width > MAX_WIDTH) {
         return { data, width: MAX_WIDTH, height: Math.round(height * (MAX_WIDTH / width)) };
      }
      return { data, width, height };
    }
    return { data, width: 450, height: 300 }; // Fallback
  } catch (e) {
    console.error(`Failed to load image: ${imgPath}`);
    return null;
  }
}

function parseInlineText(text) {
  if (!text) return [new TextRun({ text: '', font: FONT, size: BODY_SIZE })];
  const runs = [];
  // Basic markdown inline parser (handles bold, italic, code)
  const parts = text.split(/(\*\*.*?\*\*|`[^`]+`|\*[^*]+\*)/g);
  for (const part of parts) {
    if (!part) continue;
    if (part.startsWith('**') && part.endsWith('**')) {
      runs.push(new TextRun({ text: part.slice(2, -2), bold: true, font: FONT, size: BODY_SIZE }));
    } else if (part.startsWith('*') && part.endsWith('*') && !part.startsWith('**')) {
      runs.push(new TextRun({ text: part.slice(1, -1), italics: true, font: FONT, size: BODY_SIZE }));
    } else if (part.startsWith('`') && part.endsWith('`')) {
      runs.push(new TextRun({ text: part.slice(1, -1), font: "Courier New", size: CODE_SIZE }));
    } else {
      runs.push(new TextRun({ text: part, font: FONT, size: BODY_SIZE }));
    }
  }
  return runs.length > 0 ? runs : [new TextRun({ text: '', font: FONT, size: BODY_SIZE })];
}

function createTableFromToken(token) {
  try {
    const headerCells = (token.header || []).map(h => {
      const text = typeof h === 'object' ? (h.text || '') : String(h);
      return new TableCell({
        children: [new Paragraph({
          children: [new TextRun({ text, bold: true, font: FONT, size: CAPTION_SIZE })],
          alignment: AlignmentType.CENTER,
          spacing: { line: SINGLE_SPACING, before: 60, after: 60 }
        })],
        shading: { type: ShadingType.SOLID, color: "D9E2F3" },
        borders: {
          top: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
          bottom: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
          left: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
          right: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
        }
      });
    });

    const dataRows = (token.rows || []).map(row => {
      const cells = row.map(cell => {
        const text = typeof cell === 'object' ? (cell.text || '') : String(cell);
        return new TableCell({
          children: [new Paragraph({
            children: parseInlineText(text),
            spacing: { line: SINGLE_SPACING, before: 60, after: 60 }
          })],
          borders: {
            top: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
            bottom: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
            left: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
            right: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
          }
        });
      });
      return new TableRow({ children: cells });
    });

    if (headerCells.length === 0) return null;

    return new Table({
      rows: [
        new TableRow({ children: headerCells, tableHeader: true }),
        ...dataRows
      ],
      width: { size: 100, type: WidthType.PERCENTAGE },
      borders: {
        top: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
        bottom: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
        left: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
        right: { style: BorderStyle.SINGLE, size: 4, color: "000000" },
      }
    });
  } catch (e) {
    console.error("Failed to generate table:", e);
    return null;
  }
}

function processTokens(markdown) {
  const tokens = marked.lexer(markdown);
  const children = [];
  let isReferenceSection = false;

  for (const token of tokens) {
    if (token.type === 'heading') {
      const level = token.depth;
      
      let text = token.text;
      if (text === 'REFERENCES' || text === 'References') {
        isReferenceSection = true;
      }

      // Check if it's a chapter heading
      const isChapter = text.toUpperCase().startsWith("CHAPTER") || 
                        text.toUpperCase().includes("REFERENCES") || 
                        text.toUpperCase().includes("APPENDICES") ||
                        text.toUpperCase() === "DECLARATION" ||
                        text.toUpperCase() === "APPROVAL SHEET" ||
                        text.toUpperCase() === "ACKNOWLEDGEMENTS" ||
                        text.toUpperCase() === "ABSTRACT" ||
                        text.toUpperCase() === "TABLE OF CONTENTS" ||
                        text.toUpperCase() === "LIST OF FIGURES" ||
                        text.toUpperCase() === "LIST OF TABLES" ||
                        text.toUpperCase() === "TEAM CONTRIBUTIONS";
      
      if (isChapter) {
        text = text.toUpperCase();
        children.push(new Paragraph({
          children: [new TextRun({ text: text, bold: true, font: FONT, size: CHAPTER_HEADING_SIZE })],
          heading: HeadingLevel.HEADING_1,
          spacing: { before: 240, after: 240, line: LINE_SPACING },
          alignment: AlignmentType.CENTER,
          pageBreakBefore: children.length > 0
        }));
      } else {
        let size = BODY_SIZE;
        let alignment = AlignmentType.LEFT;
        
        if (level === 2) {
          size = SECTION_HEADING_SIZE;
        } else if (level === 3) {
          size = SUBSECTION_HEADING_SIZE;
        } else if (level === 4) {
          size = SUBSUBSECTION_HEADING_SIZE;
        }

        // Specific centering for front page elements
        if (text.includes('RAMDEOBABA') || text.includes('CERTIFICATE')) {
          alignment = AlignmentType.CENTER;
        }

        children.push(new Paragraph({
          children: [new TextRun({ text: text, bold: true, font: FONT, size })],
          heading: level === 2 ? HeadingLevel.HEADING_2 : (level === 3 ? HeadingLevel.HEADING_3 : HeadingLevel.HEADING_4),
          spacing: { before: 240, after: 120, line: LINE_SPACING },
          alignment: alignment
        }));
      }

    } else if (token.type === 'paragraph') {
      // Check for image
      const imgMatch = token.raw.match(/!\[.*?\]\((.*?)\)/);
      if (imgMatch) {
        const imgFile = imgMatch[1];
        const imgPath = path.resolve(__dirname, '..', imgFile);
        const imgInfo = getImageDimensions(imgPath);
        if (imgInfo) {
          children.push(new Paragraph({
            alignment: AlignmentType.CENTER,
            children: [new ImageRun({ data: imgInfo.data, transformation: { width: imgInfo.width, height: imgInfo.height } })],
            spacing: { before: 200, after: 100 }
          }));
        }
        // Add caption
        const captionMatch = token.raw.match(/!\[(.*?)\]/);
        if (captionMatch && captionMatch[1]) {
          children.push(new Paragraph({
            children: [new TextRun({ text: captionMatch[1], bold: true, font: FONT, size: CAPTION_SIZE })],
            alignment: AlignmentType.CENTER,
            spacing: { after: 240, line: SINGLE_SPACING }
          }));
        }
      } else if (isReferenceSection) {
        children.push(new Paragraph({
          children: parseInlineText(token.text),
          alignment: AlignmentType.JUSTIFIED,
          indent: { left: INDENT, hanging: INDENT },
          spacing: { line: SINGLE_SPACING, after: 120 }
        }));
      } else {
        // Normal paragraph
        // Check if it should be centered (cover page lines)
        const text = token.text;
        const isCoverPageText = text.includes("Project report submitted to") || 
                               text.includes("Bachelor of Technology") ||
                               text.includes("COMPUTER SCIENCE AND ENGINEERING") ||
                               text.includes("Department of Data Science") ||
                               text.includes("Shri Ramdeobaba College") ||
                               text.includes("May 2026") ||
                               text.includes("Under the Guidance") ||
                               text.match(/^\d+$/) || // just a number
                               text.includes("Arman Tiwari") ||
                               text.includes("Adesh Jain") ||
                               text.includes("Aditya Shukla") ||
                               text.includes("Anshul Narkhede") ||
                               text.includes("Atharva Ramawat") ||
                               text.includes("VI Semester") ||
                               text.includes("Prof. Shweta Bondre");
        
        let indent = { firstLine: INDENT };
        let alignment = AlignmentType.JUSTIFIED;

        if (isCoverPageText && children.length < 50) { // Only do this near the start
          indent = undefined;
          alignment = AlignmentType.CENTER;
        }

        children.push(new Paragraph({
          children: parseInlineText(text),
          alignment: alignment,
          indent: indent,
          spacing: { line: LINE_SPACING }
        }));
      }
    } else if (token.type === 'list') {
      const isOrdered = token.ordered;
      for (const item of (token.items || [])) {
        children.push(new Paragraph({
          children: parseInlineText(item.text),
          numbering: isOrdered ? { reference: "ordered", level: 0 } : { reference: "bullet", level: 0 },
          spacing: { line: LINE_SPACING },
          indent: { left: INDENT, hanging: 360 }
        }));
      }
    } else if (token.type === 'code') {
      const codeLines = (token.text || '').split('\n');
      for (const line of codeLines) {
        children.push(new Paragraph({
          children: [new TextRun({ text: line, font: "Courier New", size: CODE_SIZE })],
          spacing: { line: SINGLE_SPACING },
          shading: { type: ShadingType.SOLID, color: "F5F5F5" },
          indent: { left: 360 }
        }));
      }
      children.push(new Paragraph({ text: '', spacing: { after: 120 } }));
    } else if (token.type === 'table') {
      const table = createTableFromToken(token);
      if (table) {
        children.push(table);
        children.push(new Paragraph({ text: '', spacing: { after: 240 } }));
      }
    } else if (token.type === 'hr') {
      // Use standard horizontal line if needed, or skip
    }
  }
  return children;
}

async function generate() {
  console.log("Reading project_report.md...");
  const mdContent = fs.readFileSync(path.join(__dirname, '..', 'project_report.md'), 'utf8');

  // Split by section markers
  const sectionsRaw = mdContent.split(/<!--\s*SECTION:\s*(NO_NUMBER|ROMAN|ARABIC)\s*-->/);
  let parts = { NO_NUMBER: "", ROMAN: "", ARABIC: "" };
  for (let i = 1; i < sectionsRaw.length; i += 2) {
    parts[sectionsRaw[i]] = (parts[sectionsRaw[i]] || "") + sectionsRaw[i + 1];
  }

  console.log("Processing Section 1 (Cover/Certificate - no page numbers)...");
  const sec1Children = processTokens(parts.NO_NUMBER);

  console.log("Processing Section 2 (Preliminary - Roman numerals)...");
  const sec2Children = processTokens(parts.ROMAN);

  console.log("Processing Section 3 (Chapters - Arabic numerals)...");
  const sec3Children = processTokens(parts.ARABIC);

  const pageProps = { 
    margin: { top: MARGIN_TOP, bottom: MARGIN_BOTTOM, left: MARGIN_LEFT, right: MARGIN_RIGHT },
    borders: pageBorder
  };

  const doc = new Document({
    numbering: {
      config: [
        {
          reference: "ordered",
          levels: [
            { level: 0, format: "decimal", text: "%1.", alignment: AlignmentType.START, style: { paragraph: { indent: { left: INDENT, hanging: 360 } } } }
          ]
        },
        {
          reference: "bullet",
          levels: [
            { level: 0, format: "bullet", text: "\u2022", alignment: AlignmentType.START, style: { paragraph: { indent: { left: INDENT, hanging: 360 } } } }
          ]
        }
      ]
    },
    styles: {
      default: {
        document: {
          run: { font: FONT, size: BODY_SIZE },
          paragraph: { spacing: { line: LINE_SPACING } }
        },
        heading1: { run: { font: FONT, size: CHAPTER_HEADING_SIZE, bold: true } },
        heading2: { run: { font: FONT, size: SECTION_HEADING_SIZE, bold: true } },
        heading3: { run: { font: FONT, size: SUBSECTION_HEADING_SIZE, bold: true } },
      }
    },
    sections: [
      {
        properties: { page: pageProps },
        children: sec1Children.length > 0 ? sec1Children : [new Paragraph({ text: "" })]
      },
      {
        properties: {
          page: { ...pageProps, pageNumbers: { start: 2, formatType: NumberFormat.LOWER_ROMAN } }
        },
        footers: {
          default: new Footer({
            children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: BODY_SIZE })] })]
          })
        },
        children: sec2Children.length > 0 ? sec2Children : [new Paragraph({ text: "" })]
      },
      {
        properties: {
          page: { ...pageProps, pageNumbers: { start: 1, formatType: NumberFormat.DECIMAL } }
        },
        footers: {
          default: new Footer({
            children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: BODY_SIZE })] })]
          })
        },
        children: sec3Children.length > 0 ? sec3Children : [new Paragraph({ text: "" })]
      }
    ]
  });

  console.log("Packing DOCX...");
  const buffer = await Packer.toBuffer(doc);
  const outputPath = path.join(__dirname, '..', 'Project_Report.docx');
  fs.writeFileSync(outputPath, buffer);
  console.log(`✅ DOCX Generated: ${outputPath} (${(buffer.length / 1024 / 1024).toFixed(2)} MB)`);
}

generate().catch(err => { console.error("Error:", err.message); process.exit(1); });
