@echo off
title PACH SciMeta v0.1
:menu
cls
echo  PACH SciMeta v0.1
echo  ------------------------------------------------------------
echo  1  Scientometric analysis of database exports
echo  2  Make the screening workbook
echo  3  Read the included papers (PDF/Word) into the extraction workbook
echo  4  Meta-analysis and MASEM (after checking the extraction workbook)
echo  5  Make the project workbook (aim, objectives, search, criteria)
echo  6  Write the Word manuscript
echo  0  Exit
echo.
set /p C=Choose a step: 
if "%C%"=="1" goto s1
if "%C%"=="2" goto s2
if "%C%"=="3" goto s3
if "%C%"=="4" goto s4
if "%C%"=="5" goto s5
if "%C%"=="6" goto s6
if "%C%"=="0" exit /b
goto menu
:s1
set /p FILES=Drag your export files here (separated by spaces): 
set /p TITLE=Title of the review: 
python -m scimeta run -i %FILES% -o results --title "%TITLE%"
pause & goto menu
:s2
python -m scimeta screen-sheet -r results\cleaned_records.xlsx -o screening.xlsx
pause & goto menu
:s3
set /p PAPERS=Folder holding the included papers: 
set /p CB=Codebook file: 
python -m scimeta extract -p "%PAPERS%" -c "%CB%" -r results\cleaned_records.xlsx -o extraction.xlsx
pause & goto menu
:s4
set /p MODEL=Model file: 
set /p CB=Codebook file: 
python -m scimeta meta -x extraction.xlsx -m "%MODEL%" -c "%CB%" -o meta_results --log results\project_log.json --screening screening.xlsx
pause & goto menu
:s5
python -m scimeta project-template -o project.xlsx
pause & goto menu
:s6
python -m scimeta report -p project.xlsx -s results -m meta_results -x extraction.xlsx -o manuscript.docx
pause & goto menu
