# Credits and Other People's Work

This project is under the [MIT licence](LICENSE). The items below come from others
and keep their own terms. If you share the project, keep this file with it.

## In this repository
| Item | Where it comes from | Terms |
|---|---|---|
| The language model, `meaning_reader/model/` | Trained further from [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | MIT, Copyright (c) 2022 staoxiao ([notice](meaning_reader/model/LICENSE.txt)) |
| Its word list, `meaning_reader/model/vocab.txt` | Came with that model, which took it from Google's [BERT](https://github.com/google-research/bert) | BERT is under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| `data/Indian Contract Act,1872.pdf` | An Act of the Indian legislature | **Not covered by the MIT licence.** It is the text of a law and is not the author's to license. Section 52(1)(q)(ii) of the Copyright Act, 1957 allows an Act to be reproduced together with other original matter, so do not assume that you may publish this file alone |

## Used to train the model, not in this repository
800 ordinary sentences from the Contract Understanding Atticus Dataset
([CUAD](https://github.com/TheAtticusProject/cuad)) v1 by The Atticus Project, under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Single sentences were picked out
of its contracts and used as training examples. The Atticus Project does not endorse this project.

## Installed separately
These are downloaded when the tool is installed. None of them is copied here.

| Package | Licence |
|---|---|
| numpy | BSD 3-Clause, with some parts under other permissive licences |
| pdfplumber, pdfminer.six, python-docx | MIT |
| pypdfium2 | BSD 3-Clause and Apache 2.0 |
| lxml, cryptography | BSD 3-Clause (cryptography also offers Apache 2.0) |
| Pillow | MIT-CMU |
| anthropic, for the online AI only | MIT |
| pytest, reportlab (tests only) | MIT, BSD |
| pandas, matplotlib, PyPDF2 (old notebook only) | BSD, Matplotlib licence, BSD |

The user can also install these for the free AI. They are not part of this project.

| Program | Licence |
|---|---|
| [Ollama](https://github.com/ollama/ollama) | MIT |
| Gemma 4 E4B, a model by Google | [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
