const { mdToPdf } = require('md-to-pdf');
const fs = require('fs');
const path = require('path');
const { PDFDocument } = require('pdf-lib');

async function generate() {
    const mdContent = fs.readFileSync(path.join(__dirname, '..', 'project_report.md'), 'utf8');

    // Split the markdown based on our custom comments: <!-- SECTION: NO_NUMBER -->, <!-- SECTION: ROMAN -->, <!-- SECTION: ARABIC -->
    const sections = mdContent.split(/<!--\s*SECTION:\s*(NO_NUMBER|ROMAN|ARABIC)\s*-->/);
    
    // sections[0] is everything before the first tag.
    let noNumMd = "", romanMd = "", arabicMd = "";
    
    for (let i = 1; i < sections.length; i += 2) {
        const type = sections[i];
        const content = sections[i+1];
        if (type === 'NO_NUMBER') noNumMd += content;
        if (type === 'ROMAN') romanMd += content;
        if (type === 'ARABIC') arabicMd += content;
    }

    const cssPath = path.join(__dirname, 'styles.css');
    const basePdfOptions = {
        format: 'A4',
        margin: { top: '25mm', bottom: '25mm', left: '30mm', right: '20mm' },
        displayHeaderFooter: true,
        headerTemplate: '<span></span>'
    };

    console.log("Generating Section 1 (Cover pages, No number)...");
    const pdf1 = await mdToPdf({ content: noNumMd }, { 
        css: fs.readFileSync(cssPath, 'utf8'),
        pdf_options: { ...basePdfOptions, footerTemplate: '<span></span>' }
    });

    console.log("Generating Section 2 (Preliminary, Roman numbering)...");
    // Since Puppeteer only does numeric, we'll just omit numbers here or try to inject Roman via js. 
    // Wait, puppeteer page numbering is strictly <span class="pageNumber"></span> which is Arabic.
    // Instead of messing with Puppeteer, we will use pdf-lib to draw the roman numerals on the pages!
    // So we generate without numbers, then draw numbers.
    const pdf2 = await mdToPdf({ content: romanMd }, { 
        css: fs.readFileSync(cssPath, 'utf8'),
        pdf_options: { ...basePdfOptions, footerTemplate: '<span></span>' }
    });

    console.log("Generating Section 3 (Body, Arabic numbering)...");
    const pdf3 = await mdToPdf({ content: arabicMd }, { 
        css: fs.readFileSync(cssPath, 'utf8'),
        pdf_options: { ...basePdfOptions, footerTemplate: '<span></span>' }
    });

    console.log("Merging PDFs and adding page numbers...");
    const mergedPdf = await PDFDocument.create();
    
    const doc1 = await PDFDocument.load(pdf1.content);
    const doc2 = await PDFDocument.load(pdf2.content);
    const doc3 = await PDFDocument.load(pdf3.content);

    const copiedPages1 = await mergedPdf.copyPages(doc1, doc1.getPageIndices());
    copiedPages1.forEach((page) => mergedPdf.addPage(page));

    // Roman Numerals for Section 2
    const romanNumerals = ['i', 'ii', 'iii', 'iv', 'v', 'vi', 'vii', 'viii', 'ix', 'x'];
    const copiedPages2 = await mergedPdf.copyPages(doc2, doc2.getPageIndices());
    copiedPages2.forEach((page, index) => {
        const { width, height } = page.getSize();
        // Skip 'i' if needed, but Title is unnumbered. Wait, declaration is ii.
        // Assuming Declaration is the first page of Section 2, index=0 -> ii
        const roman = romanNumerals[index + 1] || romanNumerals[index]; 
        page.drawText(roman, { x: width / 2, y: 30, size: 12 });
        mergedPdf.addPage(page);
    });

    // Arabic Numerals for Section 3
    const copiedPages3 = await mergedPdf.copyPages(doc3, doc3.getPageIndices());
    copiedPages3.forEach((page, index) => {
        const { width, height } = page.getSize();
        page.drawText(String(index + 1), { x: width / 2, y: 30, size: 12 });
        mergedPdf.addPage(page);
    });

    const finalPdfBytes = await mergedPdf.save();
    fs.writeFileSync(path.join(__dirname, '..', 'Project_Report.pdf'), finalPdfBytes);
    console.log("✅ PDF Generated successfully!");
}

generate().catch(console.error);
