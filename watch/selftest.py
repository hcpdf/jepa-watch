import sys, os, urllib.parse
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check

q = 'au:"Junhan Sun"'
url = "http://export.arxiv.org/api/query?" + urllib.parse.urlencode(
    {"search_query": q, "sortBy": "submittedDate", "sortOrder": "descending", "max_results": "5"}
)
ns = {"a": "http://www.w3.org/2005/Atom"}
root = ET.fromstring(check.fetch(url))
print("=== arXiv au:\"Junhan Sun\" 最新 5 条 ===")
for e in root.findall("a:entry", ns):
    pub = (e.findtext("a:published", default="", namespaces=ns) or "").strip()[:10]
    title = " ".join((e.findtext("a:title", default="", namespaces=ns) or "").split())[:70]
    print(pub, "|", title)

print("=== 钉钉推送自检 ===")
ok = check.push_dingtalk(
    "【JEPA 监控】GitHub Actions 版已就绪\n\n"
    "这条是脚本自检，测试钉钉推送链路是否通。\n"
    "之后只有出现新代码 / 新仓库 / 新论文 / 新权重才会推送，无更新完全静默。"
)
print("push_ok =", ok)
