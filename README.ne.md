# Notebooklm-Repair: छोटो नेपाली मार्गदर्शन

यो repository शैक्षिक भिडियोको दृश्य QA, सुधार, स्वतन्त्र समीक्षा र सुरक्षित delivery को प्रक्रिया अर्को computer मा दोहोर्‍याउनका लागि हो। यसका scripts ले मात्रै भिडियो हेरेर सबै समस्या आफैँ पत्ता लगाउँदैनन्; भिडियो र narration को प्रमाण व्यक्तिले वा सक्षम agent ले जाँच्नुपर्छ।

१. Python र FFmpeg/FFprobe तयार गर्नुहोस् र [quick start](docs/quickstart.md) को synthetic demo चलाउनुहोस्।

२. Original सुरक्षित राखेर अलग working र final folder प्रयोग गर्नुहोस्। [QA workflow](docs/workflow.md) अनुसार एकपटक विस्तृत QA, संयुक्त repair र स्वतन्त्र focused review गर्नुहोस्।

३. Review गरिएको ठ्याक्कै candidate को hash मिलाएर मात्रै नयाँ output राख्नुहोस्। Audio सुनिएको छैन भने सुनेको भनेर नलेख्नुहोस्। [Verification](docs/verification.md) हेर्नुहोस्।

४. Codex मात्र वा Codex र Claude सँगै प्रयोग गर्दा [model र agent policy](docs/agents-and-models.md) हेर्नुहोस्। Medium effort सुरु गर्ने आधार हो; model, context र usage limit पहिले जाँच्नुहोस्।

५. काम रोकिए [resume र troubleshooting](docs/operations.md) अनुसार पहिले status, live process, hash र वास्तविक final location मिलाउनुहोस्।

यो repository मा निजी भिडियो, transcripts वा credentials राख्नु हुँदैन। थप विवरण र उदाहरण [मुख्य README](README.md) मा छन्।
