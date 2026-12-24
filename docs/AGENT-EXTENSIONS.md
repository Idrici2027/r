# طبقات الوكيل الاحترافية

أُضيفت أربع طبقات محلية قابلة للاختبار مستوحاة من شرح الفيديو:

- `agentz.rag.KnowledgeBase`: تقسيم نصي واسترجاع lexical حتمي مع مصدر ودليل لكل chunk. لا يدّعي embeddings عصبية، ويمكن استبدال الفهرس لاحقاً دون تغيير عقد الاستشهاد.
- `agentz.identity.AccessController`: RBAC بأدوار `user` و`manager` و`admin`، ورفض افتراضي للصلاحيات.
- `agentz.guardrails.Guardrails`: يحجب محاولات `ignore previous instructions` بالعربية والإنجليزية، ويخفي البريد والهاتف والبطاقات والرموز من المخرجات.
- `agentz.evals.EvalSuite`: حالات تقييم بسيطة لتثبيت سلوك الوكيل ومنع تراجع الـprompt أو اختيار الأدوات.

هذه الطبقات لا تفتح الشبكة ولا تنفذ أدوات وحدها. يجب أن تبقى أي أداة خلف `ToolRegistry` و`RequestExecutor` وبوابة الموافقة والتحقق الموجودة في النواة.

## التشغيل

```bash
python3 -m unittest discover -s tests -q
python3 -m unittest tests.test_agent_extensions -q
```

تُمرر صلاحيات RBAC إلى الاسترجاع عبر `AccessController.allowed_knowledge_tags()`. أما `Guardrails.filter_input` فيجب استدعاؤه قبل التخطيط، و`filter_output` قبل عرض أي ناتج للمستخدم.
