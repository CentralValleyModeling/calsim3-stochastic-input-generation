% dwrreport.cls: a LuaLaTeX report class after DWR's Accessible Template (Numbered), rev 04/2026.
% Letter paper, 1 in margins, Verdana Pro, headings in DWR teal, chapter-numbered headings,
% captions and pages (1-1, A-1), captions above figures and tables, appendix divider pages.
% The document starts with \DocumentMetadata{... tagging=on ...}: headings and captions are set
% through the kernel's tagging-aware heading templates and caption sockets.
\NeedsTeXFormat{LaTeX2e}[2026/11/01]
\ProvidesClass{dwrreport}[2026/12/03 DWR accessible report]

\LoadClass[11pt,letterpaper,oneside,openany]{report}

% -- Page --------------------------------------------------------------------------------
\RequirePackage[letterpaper,margin=1in,headsep=0.25in,headheight=14pt,footskip=0.5in]{geometry}

% -- Fonts and color ----------------------------------------------------------------------
\RequirePackage{fontspec}
\setmainfont{Verdana Pro}[
  BoldFont       = {Verdana Pro SemiBold},
  ItalicFont     = {Verdana Pro Italic},
  BoldItalicFont = {Verdana Pro SemiBold Italic}]
\setsansfont{Verdana Pro}[
  BoldFont       = {Verdana Pro SemiBold},
  ItalicFont     = {Verdana Pro Italic},
  BoldItalicFont = {Verdana Pro SemiBold Italic}]
\setmonofont{Consolas}[Scale=MatchLowercase]
\RequirePackage{unicode-math}
\setmathfont{Cambria Math}
\RequirePackage{xcolor}
\definecolor{dwrteal}{HTML}{006685}
\definecolor{dwrlink}{HTML}{0563C1}

% Body text: 10 pt on 13.5 pt, flush left, no indent, a space between paragraphs
\renewcommand\normalsize{\@setfontsize\normalsize{10pt}{13.5pt}%
  \abovedisplayskip 7pt plus 2pt minus 3pt \belowdisplayskip \abovedisplayskip
  \abovedisplayshortskip 4pt \belowdisplayshortskip 4pt}
\renewcommand\small{\@setfontsize\small{9pt}{12pt}}
\renewcommand\footnotesize{\@setfontsize\footnotesize{8pt}{10pt}}
\normalsize
\setlength\parindent{0pt}
\setlength\parskip{8pt plus 2pt minus 1pt}
\raggedbottom
% Flush left without hyphenation, as in the Word template
\AddToHook{begindocument}{\raggedright}
% Code names may break after an underscore
\DeclareRobustCommand\texttt[1]{{\ttfamily\def\_{\textunderscore\allowbreak}#1}}

% -- Report fields ------------------------------------------------------------------------
\newcommand\reportstatus[1]{\gdef\@reportstatus{#1}}   % Draft, Final, ...
\newcommand\reportdate[1]{\gdef\@reportdate{#1}}       % Month Year
\newcommand\division[1]{\gdef\@division{#1}}
\newcommand\unit[1]{\gdef\@unit{#1}}
\newcommand\coverimage[2]{\gdef\@coverimage{#1}\gdef\@coveralt{#2}}  % file, alt text
\newcommand\sealimage[1]{\gdef\@sealimage{#1}}
\reportstatus{}\reportdate{\today}\division{}\unit{}
\let\@coverimage\@empty \let\@sealimage\@empty
% The division and unit lines under the department's name, each only if given
\newcommand\dwr@orglines{\ifx\@division\@empty\else\\\@division\fi\ifx\@unit\@empty\else\\\@unit\fi}
\newcommand\footerlabel{\ifx\@reportstatus\@empty\else\@reportstatus\ \textbar\ \fi\@reportdate}

% -- Page numbers: roman in the front matter, then 1-1, 2-1, ..., A-1 ---------------------
% The heading code steps the chapter counter before it clears the page, so the page label
% takes its prefix from \dwr@pageprefix, set once the previous chapter's pages are out.
\newif\if@dwrmain
\newif\if@dwrappendix
\def\dwr@pageprefix{}
\newcommand\frontmatter{\clearpage\pagenumbering{roman}\@dwrmainfalse}
\newcommand\mainmatter{\clearpage\@dwrmaintrue\gdef\thepage{\dwr@pageprefix-\arabic{page}}}
\newcommand\dwr@chapterstart{\clearpage\thispagestyle{dwrfirst}\global\@topnum\z@
  \if@dwrmain\xdef\dwr@pageprefix{\thechapter}\global\c@page\@ne\fi
  {\color{dwrteal}\hrule height 0.5pt}\vspace{6pt}}

% -- Headings (kernel templates) -----------------------------------------------------------
\setcounter{secnumdepth}{2}
\setcounter{tocdepth}{1}
\newlength\dwrnumwidth \setlength\dwrnumwidth{0.5in}
\newcommand\dwr@headfont[2]{\normalfont\fontsize{#1}{#2}\selectfont\bfseries\color{dwrteal}}
\DeclareInstance{headformat}{dwr}{hang}{heading-indent=0pt, separator-a=, separator-b=}
\DeclareInstance{headformat}{dwrsec}{hang}{heading-indent=0pt, separator-a=, separator-b=\hspace{0.6em}}
\EditInstance{heading}{chapter}{
  , text                 = \NoValue
  , number-format        = \makebox[\dwrnumwidth][l]{#1}
  , heading-decls        = \dwr@headfont{16pt}{20pt}
  , title-decls          =
  , headformat-instance  = dwr
  , placement-start-code = \dwr@chapterstart
  , after-penalty-vspace = 0pt
  , after-vspace         = 8pt
}
\EditInstance{heading}{section}{
  , heading-decls = \dwr@headfont{14pt}{17pt}
  , before-vspace = 12pt plus 4pt minus 2pt
  , after-vspace  = 4pt
  , headformat-instance = dwrsec
}
\EditInstance{heading}{subsection}{
  , heading-decls = \dwr@headfont{12pt}{15pt}
  , before-vspace = 10pt plus 3pt minus 2pt
  , after-vspace  = 3pt
  , headformat-instance = dwrsec
}
\EditInstance{heading}{subsubsection}{
  , heading-decls = \dwr@headfont{11pt}{14pt}
  , before-vspace = 8pt plus 2pt minus 2pt
  , after-vspace  = 2pt
  , headformat-instance = dwrsec
}
% Fourth level: a run-in heading in the body font
\EditInstance{heading}{paragraph}{
  , heading-decls = \normalfont\normalsize\bfseries\color{dwrteal}
}
\renewcommand\thesection{\thechapter.\arabic{section}}

% -- Figures, tables and captions ------------------------------------------------------------
\RequirePackage{graphicx}
\RequirePackage{array}
\RequirePackage{longtable}
\RequirePackage{booktabs}
% \FloatBarrier: when floats are still waiting, end the page so they print before the next part
\newcommand\FloatBarrier{\par
  \begingroup\let\@elt\relax\edef\@tempa{\@deferlist\@dbldeferlist}%
  \ifx\@tempa\@empty\endgroup\else\endgroup\clearpage\fi}
\renewcommand\thefigure{\thechapter-\arabic{figure}}
\renewcommand\thetable{\thechapter-\arabic{table}}
\renewcommand\theequation{\thechapter-\arabic{equation}}
% Float pages start at the top
\setlength\@fptop{0pt}\setlength\@fpbot{0pt plus 1fil}
% Figures may fill most of a text page before they move to a page of their own
\renewcommand\topfraction{0.85}\renewcommand\bottomfraction{0.6}
\renewcommand\textfraction{0.1}\renewcommand\floatpagefraction{0.75}
\setcounter{topnumber}{3}\setcounter{totalnumber}{4}
\setlength\abovecaptionskip{0pt}
\setlength\belowcaptionskip{4pt}
% Caption above the figure or table: "Figure 1-1. Title", teal semibold, flush left.
% Same tagging sockets as the kernel's \@makecaption (latex-lab float code); only the layout differs.
\NewSocketPlug{caption/label}{dwr}{#1.\nobreakspace}
\AssignSocketPlug{caption/label}{dwr}
\AddToHook{begindocument/end}{%
  \long\def\@makecaption#1#2{%
    \UseHookWithArguments{cmd/@makecaption/before}{2}{#1}{#2}%
    \vskip\abovecaptionskip
    \UseTaggingSocket{caption/begin}{\@current@float@struct}%
    {\small\bfseries\color{dwrteal}\raggedright
     \UseTaggingSocket{caption/label/begin}%
     \UseSocket{caption/label}{#1}%
     \UseTaggingSocket{caption/label/end}%
     \UseTaggingSocket{para/begin}%
     #2\par}%
    \UseTaggingSocket{caption/end}%
    \vskip\belowcaptionskip}}
% Long tables: flush left, caption in the same style as above. Same tagging socket plugs as the
% latex-lab table code's \LT@makecaption; the caption box takes no width from the table.
\setlength\LTleft{0pt}\setlength\LTright{\fill}
\AddToHook{begindocument/end}{%
  \def\LT@makecaption#1#2#3{%
    \LT@mcol\LT@cols{@{}l@{}}{%
      \AssignTaggingSocketPlug{parbox/before}{noop}%
      \AssignTaggingSocketPlug{parbox/after}{noop}%
      \hbox to\z@{\parbox[t]\linewidth{%
        \reset@font\small\bfseries\color{dwrteal}\raggedright
        #1{#2.\nobreakspace}#3\par\vskip\belowcaptionskip}\hss}}}}
% Source or notes line under a figure or table (the template's Notes style)
\newcommand\dwrnote[1]{\par\vspace{3pt}{\footnotesize #1\par}}
% Table text is 9 pt; column heads semibold
\AddToHook{env/tabular/begin}{\footnotesize}
\AddToHook{env/longtable/begin}{\footnotesize}
\setlength\tabcolsep{4pt}
\renewcommand\arraystretch{1.25}
\newcommand\thead[1]{\textbf{#1}}
\setlength\LTpre{4pt}\setlength\LTpost{4pt}

% -- Lists: bullet, open circle, dash -----------------------------------------------------------
\RequirePackage{enumitem}
\setlist{topsep=2pt,itemsep=2pt,parsep=0pt}
\setlist[itemize,1]{label=\textbullet,leftmargin=0.25in}
\setlist[itemize,2]{label=$\circ$,leftmargin=0.25in}
\setlist[itemize,3]{label=\textendash,leftmargin=0.25in}
\setlist[enumerate]{leftmargin=0.3in}

% -- Headers and footers ------------------------------------------------------------------------
\RequirePackage{fancyhdr}
\fancypagestyle{dwr}{\fancyhf{}%
  \fancyhead[R]{\footnotesize\leftmark}%
  \fancyfoot[L]{\footnotesize\footerlabel}%
  \fancyfoot[R]{\footnotesize\thepage}%
  \renewcommand\headrulewidth{0pt}\renewcommand\footrulewidth{0pt}}
\fancypagestyle{dwrfirst}{\fancyhf{}%
  \fancyfoot[L]{\footnotesize\footerlabel}%
  \fancyfoot[R]{\footnotesize\thepage}%
  \renewcommand\headrulewidth{0pt}\renewcommand\footrulewidth{0pt}}
\fancypagestyle{dwrnumberonly}{\fancyhf{}%
  \fancyfoot[R]{\footnotesize\thepage}%
  \renewcommand\headrulewidth{0pt}\renewcommand\footrulewidth{0pt}}
\fancypagestyle{plain}{\fancyhf{}%
  \fancyfoot[L]{\footnotesize\footerlabel}%
  \fancyfoot[R]{\footnotesize\thepage}%
  \renewcommand\headrulewidth{0pt}\renewcommand\footrulewidth{0pt}}
\pagestyle{dwr}
\renewcommand\chaptermark[1]{\markboth{\if@dwrappendix Appendix~\thechapter\else\thechapter\fi
  \ \textbar\ #1}{}}
\renewcommand\sectionmark[1]{}

% -- Contents and lists ---------------------------------------------------------------------------
\renewcommand\contentsname{Contents}
\newcommand\dwrlisthead[1]{\par\vspace{10pt}{\dwr@headfont{12pt}{15pt}#1\par}\vspace{4pt}}
\renewcommand\@pnumwidth{2.6em}
% Ragged right, so an entry with a long SV name wraps early instead of running into the margin
\renewcommand\@tocrmarg{3.2em plus 1fil}
\renewcommand*\l@chapter[2]{\addpenalty{-\@highpenalty}\vskip 6pt
  {\bfseries\@dottedtocline{0}{0pt}{0.3in}{#1}{#2}}}
\renewcommand*\l@section{\@dottedtocline{1}{0.3in}{0.45in}}
\renewcommand*\l@subsection{\@dottedtocline{2}{0.75in}{0.6in}}
\renewcommand*\l@figure[2]{{\def\numberline##1{Figure~##1.\enspace}\@dottedtocline{1}{0pt}{0pt}{#1}{#2}}}
\renewcommand*\l@table[2]{{\def\numberline##1{Table~##1.\enspace}\@dottedtocline{1}{0pt}{0pt}{#1}{#2}}}
% The appendices list gives titles only, as in the template
\newcommand*\l@appx[2]{\par\noindent#1\par}
% Contents, then the tables, figures and appendices lists under it, as in the template.
% \appendix writes tocdepth -1 into the toc and 0 into the lists, so they cover the main body
% only; the depth is reset after each list.
\newcommand\dwrcontents{%
  \chapter*{\contentsname}\markboth{\contentsname}{}%
  {\parskip\z@\@starttoc{toc}}\setcounter{tocdepth}{1}%
  \dwrlisthead{Tables}{\parskip\z@\@starttoc{lot}}\setcounter{tocdepth}{1}%
  \dwrlisthead{Figures}{\parskip\z@\@starttoc{lof}}\setcounter{tocdepth}{1}%
  \dwrlisthead{Appendices}{\parskip\z@\@starttoc{loa}}}

% -- Appendices: a divider page, then pages A-1, A-2, ... -------------------------------------
\renewcommand\appendix{\clearpage\@dwrappendixtrue\@dwrmainfalse
  \addtocontents{toc}{\protect\setcounter{tocdepth}{-1}}%
  \addtocontents{lof}{\protect\setcounter{tocdepth}{0}}%
  \addtocontents{lot}{\protect\setcounter{tocdepth}{0}}%
  \setcounter{chapter}{0}\gdef\thechapter{\@Alph\c@chapter}}
\newcommand\appendixchapter[1]{%
  \clearpage\thispagestyle{empty}\refstepcounter{chapter}%
  \xdef\dwr@pageprefix{\thechapter}%
  \gdef\thepage{Appendix~\dwr@pageprefix}% the divider's page label
  \addcontentsline{loa}{appx}{Appendix~\thechapter.~#1}%
  \chaptermark{#1}%
  \null\vfill
  \begin{center}\dwr@headfont{16pt}{20pt}\tagpdfparaOff
    \tagstructbegin{tag=H1,title={Appendix \thechapter. #1}}\tagmcbegin{}Appendix~\thechapter.\\#1\tagmcend\tagstructend
    \par\tagpdfparaOn\end{center}%
  \vfill\null
  \clearpage\global\c@page\@ne\gdef\thepage{\dwr@pageprefix-\arabic{page}}}
\renewcommand\thesubsection{\thesection.\arabic{subsection}}

% -- Cover and inside title page --------------------------------------------------------------
\newcommand\makecover{%
  \begin{titlepage}\centering
    {\dwr@headfont{20pt}{25pt}%
     \ifx\@reportstatus\@empty\else[\@reportstatus]\ \fi\@title\par}
    \vspace{18pt}
    \ifx\@coverimage\@empty\vspace{2.5in}\else
      \includegraphics[width=\textwidth,alt={\@coveralt}]{\@coverimage}\par\fi
    \vspace{24pt}
    State of California\\California Natural Resources Agency\par
    \vspace{18pt}
    \ifx\@sealimage\@empty\else
      \includegraphics[width=1.05in,alt={Seal of the California Department of Water Resources}]{\@sealimage}\par\fi
    \vspace{18pt}
    Department of Water Resources\dwr@orglines\par
    \vfill
    \@reportdate\par\vspace{0.5in}
  \end{titlepage}\setcounter{page}{2}}
\newenvironment{insidetitle}{%
  \clearpage\thispagestyle{dwrnumberonly}%
  \begin{center}{\fontsize{14pt}{17pt}\selectfont\bfseries
    \ifx\@reportstatus\@empty\else[\@reportstatus]\ \fi\@title\par}\vspace{18pt}
    California Department of Water Resources\dwr@orglines\end{center}\vspace{24pt}}{\clearpage}
% The preparation team as plain lines (not a layout table): groups, then one person a line
\newenvironment{preparers}{\par{\dwr@headfont{12pt}{15pt}Report Preparation Team\par}\vspace{2pt}}{\par}
\newcommand\preparergroup[1]{\par\vspace{8pt}{\bfseries #1\par}\vspace{2pt}}
\newcommand\preparer[1]{\par{\hangindent=0.25in\hangafter=1 #1\par}}

% -- Executive summary and acronyms -------------------------------------------------------------
\newcommand\executivesummary{\chapter*{Executive Summary}\markboth{Executive Summary}{}}
\newenvironment{acronyms}{\dwrlisthead{Acronyms and Abbreviations}%
  \begin{longtable}{@{}p{1.3in}p{5in}@{}}\thead{Term}&\thead{Definition}\\\endhead}%
  {\end{longtable}}

% -- Notes (the pages' admonitions) ------------------------------------------------------------
\newcommand\dwrtab[1]{\par\textbf{#1}\par}
\newenvironment{dwrbox}[1]{\par\vspace{4pt}{\bfseries\color{dwrteal}#1\par}\nopagebreak
  \leftskip0.2in}{\par\vspace{4pt}}
% Code notes: where the methods of a section live in the repository, as an unnumbered heading one
% level below the unit the note closes and a two-column table. It must be the last thing in its
% unit, since text after it falls under its heading. \begin{codenotes} ends a \section,
% \begin{codenotes}[section] a \chapter; one \codeitem{words of the text}{names} per row, no blank
% lines between rows. tabular, not longtable, which steps the table counter without a caption.
\newcommand\codenotesname{Code notes}
\newenvironment{codenotes}[1][subsection]{%
  \par\csname #1\endcsname*{\codenotesname}%
  \begin{tabular}{@{}>{\raggedright\arraybackslash}p{2.2in}>{\raggedright\arraybackslash}p{4.0in}@{}}
  \toprule
  \thead{In the text} & \thead{In the repository} \\
  \midrule}{%
  \bottomrule
  \end{tabular}\par}
\newcommand\codeitem[2]{#1 & #2 \\}

% -- Links ---------------------------------------------------------------------------------------
\RequirePackage{hyperref}
\hypersetup{colorlinks=true,linkcolor=.,citecolor=.,urlcolor=dwrlink,
  pdfdisplaydoctitle=true,bookmarksnumbered=true}
\urlstyle{same}
