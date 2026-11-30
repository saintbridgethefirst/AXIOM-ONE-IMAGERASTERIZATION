# Word version of the report

`../group_report.docx` is made from `../main.tex` so the team can type the
student numbers in Word or Pages (the yellow line under the title is in the
first-page header: double-click it to edit).

Rebuild after changing `main.tex`:

```sh
pip install pymupdf && npm install docx
python3 tex2json.py .. build/          # main.tex + report_numbers.tex -> blocks + PNG figures
FIGSCALE=0.82 node build_docx.js build/report.json ../group_report.docx
```

The LaTeX PDF (`../main.pdf`) is the reference layout; Word wraps Arial
slightly wider, so figures are scaled to 82 % to keep three pages.
