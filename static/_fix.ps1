$file = 'd:\Project\AI_API_setting\static\index.html'
$lines = [System.IO.File]::ReadAllLines($file, [System.Text.Encoding]::UTF8)
$head = $lines[0..452]   # 1-453 行
$tail = $lines[592..($lines.Count-1)]  # 593-末尾

$newBlock = @'
// =============== 字段设置与提示词（提示词设置 Tab 第三部分） ===============
let EDITING_FIELD_INDEX = -1;

function escapeHtml(s){
  return String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

function renderFieldList(){
  const container = document.getElementById("fieldListItems");
  document.getElementById("fieldListCount").textContent = CURRENT_FIELDS.length;
  if(!CURRENT_FIELDS.length){
    container.innerHTML = '<div style="color:var(--hint);font-style:italic;padding:20px 8px;text-align:center">暂无字段，点上方添加字段</div>';
    return;
  }
  container.innerHTML = CURRENT_FIELDS.map((f, i) => {
    const tags = [];
    tags.push('<span class="ftype">'+escapeHtml(f.type||"string")+'</span>');
    if(f.required) tags.push('<span class="ftype" style="background:#fef2f2;color:#dc2626">必填</span>');
    return '<div class="field-item'+(EDITING_FIELD_INDEX===i?" active":"")+'" onclick="selectFieldForEdit('+i+')">'+
      '<div><span class="fname">'+escapeHtml(f.name||"")+'</span> '+tags.join("")+'</div>'+
      '<span class="del" onclick="deleteField('+i+');event.stopPropagation();" title="删除">x</span>'+
    '</div>';
  }).join("");
}

function addField(){
  EDITING_FIELD_INDEX = -1;
  document.getElementById("fieldEditor").style.display = "flex";
  document.getElementById("fieldEditorPlaceholder").style.display = "none";
  document.getElementById("fe_name").value = "";
  document.getElementById("fe_type").value = "string";
  document.getElementById("fe_required").value = "false";
  document.getElementById("fe_max_length").value = "0";
  document.getElementById("fe_enum").value = "";
  document.getElementById("fe_pattern").value = "";
  document.getElementById("fe_min_value").value = "";
  document.getElementById("fe_max_value").value = "";
  document.getElementById("fe_description").value = "";
  document.getElementById("fe_prompt").value = "";
  document.getElementById("fe_name").focus();
  renderFieldList();
}

function selectFieldForEdit(idx){
  EDITING_FIELD_INDEX = idx;
  const f = CURRENT_FIELDS[idx];
  if(!f){ return; }
  document.getElementById("fieldEditor").style.display = "flex";
  document.getElementById("fieldEditorPlaceholder").style.display = "none";
  document.getElementById("fe_name").value = f.name || "";
  document.getElementById("fe_type").value = f.type || "string";
  document.getElementById("fe_required").value = String(f.required || false);
  document.getElementById("fe_max_length").value = f.max_length || 0;
  document.getElementById("fe_enum").value = (f.enum || []).join(",");
  document.getElementById("fe_pattern").value = f.pattern || "";
  document.getElementById("fe_min_value").value = f.min_value != null ? f.min_value : "";
  document.getElementById("fe_max_value").value = f.max_value != null ? f.max_value : "";
  document.getElementById("fe_description").value = f.description || "";
  document.getElementById("fe_prompt").value = f.prompt || "";
  renderFieldList();
}

async function saveFieldProps(){
  const name = document.getElementById("fe_name").value.trim();
  if(!name){
    toast(document.getElementById("fieldEditorToast"),"字段名称不能为空",false);
    clearToast(document.getElementById("fieldEditorToast"));
    return;
  }
  const enumStr = document.getElementById("fe_enum").value.trim();
  const minVal = document.getElementById("fe_min_value").value.trim();
  const maxVal = document.getElementById("fe_max_value").value.trim();
  const field = {
    name: name,
    type: document.getElementById("fe_type").value,
    required: document.getElementById("fe_required").value === "true",
    max_length: parseInt(document.getElementById("fe_max_length").value) || 0,
    enum: enumStr ? enumStr.split(",").map(s => s.trim()).filter(s => s) : [],
    pattern: document.getElementById("fe_pattern").value.trim(),
    min_value: minVal !== "" ? parseFloat(minVal) : null,
    max_value: maxVal !== "" ? parseFloat(maxVal) : null,
    description: document.getElementById("fe_description").value,
    prompt: document.getElementById("fe_prompt").value,
    subfields: [],
  };
  if(EDITING_FIELD_INDEX >= 0 && CURRENT_FIELDS[EDITING_FIELD_INDEX]){
    field.subfields = CURRENT_FIELDS[EDITING_FIELD_INDEX].subfields || [];
  }
  try{
    if(EDITING_FIELD_INDEX < 0){
      CURRENT_FIELDS.push(field);
      EDITING_FIELD_INDEX = CURRENT_FIELDS.length - 1;
    } else {
      CURRENT_FIELDS[EDITING_FIELD_INDEX] = field;
    }
    await jput("/api/config/fields", CURRENT_FIELDS);
    toast(document.getElementById("fieldEditorToast"),"字段已保存",true);
    renderFieldList();
    updateFieldStat();
  }catch(e){
    toast(document.getElementById("fieldEditorToast"),"保存失败："+e.message,false);
  }
  clearToast(document.getElementById("fieldEditorToast"));
}

async function deleteField(idx){
  if(!confirm("确认删除字段："+(CURRENT_FIELDS[idx]?.name||"")+"？")) return;
  CURRENT_FIELDS.splice(idx, 1);
  if(EDITING_FIELD_INDEX === idx){
    EDITING_FIELD_INDEX = -1;
    document.getElementById("fieldEditor").style.display = "none";
    document.getElementById("fieldEditorPlaceholder").style.display = "flex";
  } else if(EDITING_FIELD_INDEX > idx){
    EDITING_FIELD_INDEX--;
  }
  try{
    await jput("/api/config/fields", CURRENT_FIELDS);
    toast(document.getElementById("fieldEditorToast"),"字段已删除",true);
    renderFieldList();
    updateFieldStat();
  }catch(e){
    toast(document.getElementById("fieldEditorToast"),"删除失败："+e.message,false);
  }
  clearToast(document.getElementById("fieldEditorToast"));
}

function deleteCurrentField(){
  if(EDITING_FIELD_INDEX < 0){
    toast(document.getElementById("fieldEditorToast"),"请先选择字段",false);
    clearToast(document.getElementById("fieldEditorToast"));
    return;
  }
  deleteField(EDITING_FIELD_INDEX);
}

function updateFieldStat(){
  const stat = document.getElementById("fieldStat");
  if(stat) stat.textContent = CURRENT_FIELDS.length ? " - "+CURRENT_FIELDS.length+" 字段" : "";
}
'@

# 将新块按换行分割
$newLines = $newBlock -split "`r?`n"
$result = New-Object System.Collections.ArrayList
$result.AddRange($head)
$result.AddRange($newLines)
$result.AddRange($tail)

# 用 UTF8 without BOM 写入
$utf8NoBom = New-Object System.Text.UTF8Encoding $false
[System.IO.File]::WriteAllLines($file, $result, $utf8NoBom)
Write-Host "Done. New line count: $($result.Count)"
