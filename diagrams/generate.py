from pathlib import Path
import subprocess
root=Path(__file__).parent
def produce(name, body, rankdir='TB'):
    if name not in ("architecture","test_main"):
        body=body.replace('label="Начало', 'label="Старт').replace('label="Конец"', 'label="Окончание"')
    source='digraph G { graph [rankdir='+rankdir+', bgcolor="white", margin=0.1, nodesep=0.35, ranksep=0.35]; node [fontname="DejaVu Sans", fontsize=13, shape=box, color=black, style=solid, margin="0.14,0.09"]; edge [fontname="DejaVu Sans",fontsize=11,arrowsize=0.75,color=black];\n'+body+'\n}'
    p=root/(name+'.dot');p.write_text(source)
    subprocess.run(['dot','-Tpng','-Gdpi=190',str(p),'-o',str(root/(name+'.png'))],check=True)
produce('architecture',"""
client [label="Клиент (браузер / curl)",shape=parallelogram];
route [label="HTTP-маршрут Individual::init_routes()"];
auth [label="Auth::auth()\nТокен → user_id"];
db [label="SQLite\nusers, sessions, works",shape=cylinder];
parse [label="parse()\nJSON → Input"];
valid [label="validate()\nInput → ошибка"];
calc [label="calculate()\nInput → Output"];
helpers [label="annualNumerator()\ncalculatePremium()\ncalculateInsuredSum()"];
js [label="to_json()\nOutput → JSON"];
save [label="Маршрут: INSERT works\nи формирование HTTP-ответа"];
resp [label="JSON-ответ клиенту",shape=parallelogram];
client->route [label="HTTP, JSON"];
route->auth [label="Bearer"]; auth->db [label="сессия"];
route->parse [label="body"]; parse->valid [label="Input"]; valid->calc [label="без ошибок"];
calc->helpers [label="параметры"]; helpers->calc [label="результат",constraint=false]; calc->js [label="Output"];
js->save [label="JSON"]; save->db [label="данные",constraint=false]; save->resp [label="200"];
valid->resp [label="400"]; auth->resp [label="401"];
""")
produce('route','''
st [label="Начало",shape=oval]; req [label="Получить HTTP-запрос",shape=parallelogram]; auth [label="Auth::auth():\nтокен действителен?",shape=diamond]; unauth [label="Ответ 401",shape=parallelogram]; p [label="parse(body)",shape=box,peripheries=2]; v [label="validate(Input)",peripheries=2]; ok [label="Ошибка\nотсутствует?",shape=diamond]; bad [label="Ответ 400 + причина",shape=parallelogram]; calc [label="calculate(Input)",peripheries=2]; js [label="to_json(Output)",peripheries=2]; db [label="Записать в works"]; res [label="Ответ 200 + JSON",shape=parallelogram]; end [label="Конец",shape=oval];
st->req->auth; auth->unauth[label="Нет"]; auth->p[label="Да"]; unauth->end; p->v->ok; ok->bad[label="Нет"]; bad->end; ok->calc[label="Да"]; calc->js->db->res->end;
''')
produce('parse',"""
s [label="Начало",shape=oval]; i [label="Тело JSON",shape=parallelogram]; lim [label="Длина ≤ 4096\nи начальная { ?",shape=diamond]; empty [label="Следующий символ } ?",shape=diamond]; fields [label="Разобрать поля\n(Рисунок 2.4)",peripheries=2]; success [label="Поля разобраны?",shape=diamond]; tail [label="После }\nтолько пробелы?",shape=diamond]; clear [label="Очистить error"]; err [label="Сохранить сообщение\nоб ошибке"]; out [label="Вернуть Input",shape=parallelogram]; e [label="Конец",shape=oval];
s->i->lim; lim->empty[label="Да"]; lim->err[label="Нет"]; empty->tail[label="Да"]; empty->fields[label="Нет"]; fields->success; success->tail[label="Да"]; success->err[label="Нет"]; tail->clear[label="Да"]; tail->err[label="Нет"]; clear->out; err->out; out->e;
""")
produce('parse_fields',"""
s [label="Начало разбора полей",shape=oval]; f [label="Прочитать имя, число, разделитель"]; match [label="Синтаксис поля\nкорректен?",shape=diamond]; dup [label="Ключ уже есть?",shape=diamond]; number [label="Число конечное\nи разобрано?",shape=diamond]; save [label="Записать values[key]"]; close [label="Разделитель } ?",shape=diamond]; err [label="Установить причину\nошибки"]; success [label="Вернуть успешный статус",shape=oval]; fail [label="Вернуть отказ",shape=oval];
s->f->match; match->dup[label="Да"]; match->err[label="Нет"]; dup->err[label="Да"]; dup->number[label="Нет"]; number->err[label="Нет"]; number->save[label="Да"]; save->close; close->f[label="Нет"]; close->success[label="Да"]; err->fail;
""")
produce('validate',"""
s [label="Начало",shape=oval]; i [label="Input",shape=parallelogram]; p [label="Ошибка parse?",shape=diamond]; fields [label="5 общих полей\nприсутствуют?",shape=diamond]; mode [label="mode = 1 или 2?",shape=diamond]; req [label="Выбрать insured_sum / budget"]; exact [label="Нужное поле есть\nи всего 6 полей?",shape=diamond]; r [label="Проверить диапазоны\n(Рисунок 2.6)",peripheries=2]; err [label="Вернуть строку ошибки",shape=parallelogram]; e [label="Конец",shape=oval];
s->i->p; p->err[label="Да"]; p->fields[label="Нет"]; fields->err[label="Нет"]; fields->mode[label="Да"]; mode->err[label="Нет"]; mode->req[label="Да"]; req->exact; exact->err[label="Нет"]; exact->r[label="Да"]; r->e; err->e;
""")
produce('validate_ranges',"""
s [label="Начало проверки диапазонов",shape=oval]; property [label="property_type —\nцелое от 1 до 3?",shape=diamond]; risk [label="risk_level —\nцелое от 1 до 3?",shape=diamond]; security [label="security = 0 или 1?",shape=diamond]; months [label="months — целое\nот 1 до 12?",shape=diamond]; amount [label="Сумма / бюджет — целое\nот 1 до 1 млрд?",shape=diamond]; err [label="Вернуть конкретную\nстроку ошибки",shape=parallelogram]; ok [label="Вернуть пустую строку",shape=parallelogram]; e [label="Конец",shape=oval];
s->property; property->risk[label="Да"]; property->err[label="Нет"]; risk->security[label="Да"]; risk->err[label="Нет"]; security->months[label="Да"]; security->err[label="Нет"]; months->amount[label="Да"]; months->err[label="Нет"]; amount->err[label="Нет"]; amount->ok[label="Да"]; err->e; ok->e;
""")
produce('calculate','''
s [label="Начало",shape=oval]; in [label="Проверенные данные Input",shape=parallelogram]; num [label="annual = B[type] × R[risk] × K[security]\nnum = annual × months",shape=box]; mode [label="mode = 1?",shape=diamond]; direct [label="sum = insured_sum"]; inv [label="sum = calculateInsuredSum(budget, num)",peripheries=2]; p [label="premium_kopecks = calculatePremium(sum, num)",peripheries=2]; out [label="Output: сумма, тарифы, премия,\nпризнак лимита",shape=parallelogram]; e [label="Конец",shape=oval];
s->in->num->mode; mode->direct[label="Да"]; mode->inv[label="Нет"]; direct->p; inv->p; p->out->e;
''')
produce('direct','''
s [label="Начало",shape=oval]; i [label="sum, num",shape=parallelogram]; c [label="p = (sum × num × 100 + D/2) div D"]; o [label="Вернуть p (копейки)",shape=parallelogram]; e [label="Конец",shape=oval]; s->i->c->o->e;
''')
produce('inverse','''
s [label="Начало",shape=oval]; i [label="budget, num",shape=parallelogram]; v [label="sum = budget × D div num"]; q [label="sum > 1 млрд?",shape=diamond]; cap [label="sum = 1 млрд"]; o [label="Вернуть sum (рубли)",shape=parallelogram]; e [label="Конец",shape=oval]; s->i->v->q; q->cap[label="Да"]; q->o[label="Нет"]; cap->o->e;
''')
produce('serialize','''
s [label="Начало",shape=oval]; i [label="Output",shape=parallelogram]; c [label="Создать поток,\nзадать классическую локаль"]; f [label="Записать поля JSON:\nmode, insured_sum, тарифы,\nпремия с 2 знаками, limit_reached"]; o [label="Вернуть строку JSON",shape=parallelogram]; e [label="Конец",shape=oval]; s->i->c->f->o->e;
''')
produce('in_range','''
s [label="Старт",shape=oval]; i [label="x, lo, hi",shape=parallelogram]; q [label="x конечное, lo ≤ x ≤ hi\\nи floor(x) = x?",shape=diamond]; yes [label="Вернуть true",shape=parallelogram]; no [label="Вернуть false",shape=parallelogram]; e [label="Окончание",shape=oval];
s->i->q; q->yes[label="Да"]; q->no[label="Нет"]; yes->e; no->e;
''')
produce('annual_numerator','''
s [label="Старт",shape=oval]; i [label="type, risk, security",shape=parallelogram]; op [label="A = BASE_BP[type − 1] ×\\nRISK_PCT[risk − 1] ×\\nSECURITY_PCT[security]"]; out [label="Вернуть A",shape=parallelogram]; e [label="Окончание",shape=oval]; s->i->op->out->e;
''')
produce('run_tests','''
s [label="Старт",shape=oval]; cases [label="Создать массив 20 случаев\\nи пустой results"]; next [label="Есть следующий\\nтест?",shape=diamond]; pv [label="parse(body), validate(Input)"]; err [label="Ожидается ошибка?",shape=diamond]; compare_err [label="Сравнить строку ошибки"]; ok [label="Валидация успешна?",shape=diamond]; calc [label="calculate(Input)";peripheries=2]; comp [label="Сравнить mode, сумму, тарифы,\\nпремию, признак лимита"]; fail [label="passed = false"]; add [label="Добавить результат в results"]; ret [label="Вернуть results",shape=parallelogram]; e [label="Окончание",shape=oval];
s->cases->next; next->ret[label="Нет"]; next->pv[label="Да"]; pv->err; err->compare_err[label="Да"]; err->ok[label="Нет"]; ok->calc[label="Да"]; ok->fail[label="Нет"]; calc->comp; comp->add; compare_err->add; fail->add; add->next; ret->e;
''')
produce('test_main','''
s [label="Начало",shape=oval]; r [label="results = runTests()",peripheries=2]; n [label="passed = 0"]; next [label="Есть следующий\\nрезультат?",shape=diamond]; ok [label="r.passed?",shape=diamond]; inc [label="passed = passed + 1"]; print [label="Вывести имя, ожидание,\\nфакт и статус",shape=parallelogram]; total [label="Вывести passed / results.size()",shape=parallelogram]; all [label="Все тесты прошли?",shape=diamond]; ret0 [label="return 0"]; ret1 [label="return 1"]; e [label="Конец",shape=oval];
s->r->n->next; next->ok[label="Да"]; ok->inc[label="Да"]; ok->print[label="Нет"]; inc->print; print->next; next->total[label="Нет"]; total->all; all->ret0[label="Да"]; all->ret1[label="Нет"]; ret0->e; ret1->e;
''')
