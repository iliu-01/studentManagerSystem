import sqlite3
from datetime import date
from flask import Flask, g, jsonify, render_template_string, request

app = Flask(__name__)
DATABASE = "dorm.db"

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_number TEXT NOT NULL UNIQUE,
            building TEXT NOT NULL DEFAULT 'A栋',
            floor INTEGER NOT NULL DEFAULT 1,
            capacity INTEGER NOT NULL DEFAULT 4,
            price REAL NOT NULL DEFAULT 800,
            status TEXT NOT NULL DEFAULT 'available'
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            student_no TEXT NOT NULL UNIQUE,
            gender TEXT NOT NULL DEFAULT '男',
            phone TEXT,
            room_id INTEGER,
            check_in_date TEXT,
            FOREIGN KEY (room_id) REFERENCES rooms(id)
        );
        CREATE TABLE IF NOT EXISTS check_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            student_name TEXT NOT NULL,
            room_number TEXT NOT NULL,
            action TEXT NOT NULL,
            action_date TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id)
        );
    """)
    db.commit()
    db.close()

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>宿舍管理系统</title>
<link href="https://cdn.bootcdn.net/ajax/libs/twitter-bootstrap/5.3.0/css/bootstrap.min.css" rel="stylesheet">
<link href="https://cdn.bootcdn.net/ajax/libs/bootstrap-icons/1.10.5/font/bootstrap-icons.css" rel="stylesheet">
<style>
body{background:#f5f7fa;font-family:'Microsoft YaHei',sans-serif}
.nav-tabs .nav-link{color:#555;border:none;padding:12px 24px;font-size:15px}
.nav-tabs .nav-link.active{color:#4361ee;background:transparent;border-bottom:3px solid #4361ee;font-weight:600}
.card{border:none;border-radius:12px;box-shadow:0 2px 12px rgba(0,0,0,.06)}
.stat-card{border-radius:12px;padding:24px;color:#fff;transition:transform .2s}
.stat-card:hover{transform:translateY(-3px)}
.stat-card.blue{background:linear-gradient(135deg,#4361ee,#3a86ff)}
.stat-card.green{background:linear-gradient(135deg,#06d6a0,#06d6c0)}
.stat-card.orange{background:linear-gradient(135deg,#fb8500,#ffb703)}
.stat-card.red{background:linear-gradient(135deg,#e63946,#f25c54)}
.stat-card .stat-icon{font-size:2.5rem;opacity:.8}
.stat-card .stat-num{font-size:2rem;font-weight:700}
.btn-action{padding:4px 10px;font-size:13px;border-radius:6px;margin:0 2px}
.table th{background:#f8f9fa;font-weight:600;font-size:14px;border-bottom:2px solid #dee2e6}
.table td{font-size:14px;vertical-align:middle}
.badge-room-full{background:#f8d7da;color:#842029}
.badge-room-available{background:#d1e7dd;color:#0f5132}
.modal-header{background:#f8f9fa;border-radius:12px 12px 0 0}
.search-box{border-radius:20px;padding:8px 16px;border:1px solid #ddd;width:260px}
.search-box:focus{outline:none;border-color:#4361ee;box-shadow:0 0 0 3px rgba(67,97,238,.15)}
</style>
</head>
<body>
<div class="container-fluid py-3 px-4">
    <div class="d-flex align-items-center mb-3">
        <i class="bi bi-building fs-3 me-2" style="color:#4361ee"></i>
        <h4 class="mb-0 fw-bold">宿舍管理系统</h4>
        <span class="ms-auto text-muted small" id="currentDate"></span>
    </div>

    <ul class="nav nav-tabs mb-3" id="mainTab">
        <li class="nav-item"><a class="nav-link active" data-bs-toggle="tab" href="#tab-dashboard"><i class="bi bi-speedometer2 me-1"></i>仪表盘</a></li>
        <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-students"><i class="bi bi-people me-1"></i>学生管理</a></li>
        <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-rooms"><i class="bi bi-door-open me-1"></i>房间管理</a></li>
        <li class="nav-item"><a class="nav-link" data-bs-toggle="tab" href="#tab-records"><i class="bi bi-journal-text me-1"></i>入住记录</a></li>
    </ul>

    <div class="tab-content">
        <!-- ===== 仪表盘 ===== -->
        <div class="tab-pane fade show active" id="tab-dashboard">
            <div class="row g-3 mb-3" id="statsRow">
                <div class="col-md-3"><div class="stat-card blue"><div class="d-flex justify-content-between"><div><div class="stat-num" id="statRooms">0</div><div>宿舍总数</div></div><div class="stat-icon"><i class="bi bi-building"></i></div></div></div></div>
                <div class="col-md-3"><div class="stat-card green"><div class="d-flex justify-content-between"><div><div class="stat-num" id="statStudents">0</div><div>在住学生</div></div><div class="stat-icon"><i class="bi bi-people-fill"></i></div></div></div></div>
                <div class="col-md-3"><div class="stat-card orange"><div class="d-flex justify-content-between"><div><div class="stat-num" id="statBeds">0</div><div>床位总数</div></div><div class="stat-icon"><i class="bi bi-grid-3x3-gap-fill"></i></div></div></div></div>
                <div class="col-md-3"><div class="stat-card red"><div class="d-flex justify-content-between"><div><div class="stat-num" id="statRate">0%</div><div>入住率</div></div><div class="stat-icon"><i class="bi bi-pie-chart-fill"></i></div></div></div></div>
            </div>
            <div class="row g-3">
                <div class="col-md-6">
                    <div class="card p-3"><h6 class="fw-bold mb-3"><i class="bi bi-building me-1"></i>各楼栋入住情况</h6><div id="buildingStats"></div></div>
                </div>
                <div class="col-md-6">
                    <div class="card p-3"><h6 class="fw-bold mb-3"><i class="bi bi-clock-history me-1"></i>最近入住记录</h6><div id="recentRecords"></div></div>
                </div>
            </div>
        </div>

        <!-- ===== 学生管理 ===== -->
        <div class="tab-pane fade" id="tab-students">
            <div class="card p-3">
                <div class="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
                    <div class="d-flex gap-2 align-items-center">
                        <input class="search-box" id="studentSearch" placeholder="搜索学号/姓名...">
                        <select class="form-select form-select-sm" id="studentGenderFilter" style="width:100px"><option value="">全部性别</option><option value="男">男</option><option value="女">女</option></select>
                    </div>
                    <button class="btn btn-primary btn-sm" onclick="showStudentModal()"><i class="bi bi-plus-lg"></i> 添加学生</button>
                </div>
                <div class="table-responsive">
                    <table class="table table-hover align-middle">
                        <thead><tr><th>学号</th><th>姓名</th><th>性别</th><th>电话</th><th>宿舍号</th><th>入住日期</th><th>操作</th></tr></thead>
                        <tbody id="studentTableBody"></tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- ===== 房间管理 ===== -->
        <div class="tab-pane fade" id="tab-rooms">
            <div class="card p-3">
                <div class="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
                    <div class="d-flex gap-2 align-items-center">
                        <input class="search-box" id="roomSearch" placeholder="搜索房间号...">
                        <select class="form-select form-select-sm" id="buildingFilter" style="width:100px"><option value="">全部楼栋</option></select>
                    </div>
                    <button class="btn btn-primary btn-sm" onclick="showRoomModal()"><i class="bi bi-plus-lg"></i> 添加房间</button>
                </div>
                <div class="table-responsive">
                    <table class="table table-hover align-middle">
                        <thead><tr><th>房间号</th><th>楼栋</th><th>楼层</th><th>容纳人数</th><th>已住人数</th><th>费用(元/月)</th><th>状态</th><th>操作</th></tr></thead>
                        <tbody id="roomTableBody"></tbody>
                    </table>
                </div>
            </div>
        </div>

        <!-- ===== 入住记录 ===== -->
        <div class="tab-pane fade" id="tab-records">
            <div class="card p-3">
                <div class="mb-3"><input class="search-box" id="recordSearch" placeholder="搜索记录..."></div>
                <div class="table-responsive">
                    <table class="table table-hover align-middle">
                        <thead><tr><th>时间</th><th>学生姓名</th><th>宿舍号</th><th>操作类型</th></tr></thead>
                        <tbody id="recordTableBody"></tbody>
                    </table>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- ===== 学生弹窗 ===== -->
<div class="modal fade" id="studentModal" tabindex="-1">
    <div class="modal-dialog"><div class="modal-content">
        <div class="modal-header"><h6 class="modal-title fw-bold" id="studentModalTitle">添加学生</h6><button class="btn-close" data-bs-dismiss="modal"></button></div>
        <div class="modal-body">
            <input type="hidden" id="studentId">
            <div class="mb-2"><label class="form-label small">学号 <span class="text-danger">*</span></label><input class="form-control form-control-sm" id="studentNo"></div>
            <div class="mb-2"><label class="form-label small">姓名 <span class="text-danger">*</span></label><input class="form-control form-control-sm" id="studentName"></div>
            <div class="mb-2"><label class="form-label small">性别</label><select class="form-select form-select-sm" id="studentGender"><option value="男">男</option><option value="女">女</option></select></div>
            <div class="mb-2"><label class="form-label small">电话</label><input class="form-control form-control-sm" id="studentPhone"></div>
            <div class="mb-2"><label class="form-label small">分配宿舍</label><select class="form-select form-select-sm" id="studentRoom"><option value="">暂不分配</option></select></div>
            <div class="mb-2"><label class="form-label small">入住日期</label><input type="date" class="form-control form-control-sm" id="studentCheckIn"></div>
        </div>
        <div class="modal-footer"><button class="btn btn-secondary btn-sm" data-bs-dismiss="modal">取消</button><button class="btn btn-primary btn-sm" onclick="saveStudent()">保存</button></div>
    </div></div>
</div>

<!-- ===== 房间弹窗 ===== -->
<div class="modal fade" id="roomModal" tabindex="-1">
    <div class="modal-dialog"><div class="modal-content">
        <div class="modal-header"><h6 class="modal-title fw-bold" id="roomModalTitle">添加房间</h6><button class="btn-close" data-bs-dismiss="modal"></button></div>
        <div class="modal-body">
            <input type="hidden" id="roomId">
            <div class="row">
                <div class="col-6 mb-2"><label class="form-label small">房间号 <span class="text-danger">*</span></label><input class="form-control form-control-sm" id="roomNumber"></div>
                <div class="col-6 mb-2"><label class="form-label small">楼栋</label><input class="form-control form-control-sm" id="roomBuilding" value="A栋"></div>
                <div class="col-6 mb-2"><label class="form-label small">楼层</label><input type="number" class="form-control form-control-sm" id="roomFloor" value="1" min="1"></div>
                <div class="col-6 mb-2"><label class="form-label small">容纳人数</label><input type="number" class="form-control form-control-sm" id="roomCapacity" value="4" min="1"></div>
                <div class="col-6 mb-2"><label class="form-label small">费用(元/月)</label><input type="number" step="0.01" class="form-control form-control-sm" id="roomPrice" value="800"></div>
            </div>
        </div>
        <div class="modal-footer"><button class="btn btn-secondary btn-sm" data-bs-dismiss="modal">取消</button><button class="btn btn-primary btn-sm" onclick="saveRoom()">保存</button></div>
    </div></div>
</div>

<script src="https://cdn.bootcdn.net/ajax/libs/twitter-bootstrap/5.3.0/js/bootstrap.bundle.min.js"></script>
<script>
const $=s=>document.querySelector(s);
const $$=s=>document.querySelectorAll(s);

document.getElementById('currentDate').textContent = new Date().toLocaleDateString('zh-CN',{year:'numeric',month:'long',day:'numeric',weekday:'long'});

let studentModal, roomModal;
document.addEventListener('DOMContentLoaded',()=>{
    studentModal = new bootstrap.Modal('#studentModal');
    roomModal = new bootstrap.Modal('#roomModal');
    loadStats();
    loadStudents();
    loadRooms();
    loadRecords();
    loadBuildingFilter();
});

// ============ API ============
async function api(url, opt={}){
    let cfg={headers:{'Content-Type':'application/json'},...opt};
    if(cfg.body && typeof cfg.body==='object') cfg.body=JSON.stringify(cfg.body);
    let r=await fetch(url,cfg);
    return r.json();
}

// ============ 仪表盘 ============
async function loadStats(){
    let d=await api('/api/stats');
    $('#statRooms').textContent=d.total_rooms;
    $('#statStudents').textContent=d.occupied_count;
    $('#statBeds').textContent=d.total_beds;
    $('#statRate').textContent=d.rate+'%';
    let h='';d.buildings.forEach(b=>{
        let pct=b.capacity>0?Math.round(b.occupied/b.capacity*100):0;
        let cl=pct>=100?'bg-danger':pct>=80?'bg-warning':'bg-success';
        h+=`<div class="d-flex align-items-center mb-2"><span class="me-2" style="width:50px">${b.building}</span><div class="flex-grow-1 progress" style="height:20px"><div class="progress-bar ${cl}" style="width:${pct}%">${b.occupied}/${b.capacity}</div></div></div>`;
    });
    $('#buildingStats').innerHTML=h||'<p class="text-muted">暂无数据</p>';
    let rd=await api('/api/check_records?limit=8');
    let rh='';rd.data.forEach(r=>{
        let badge=r.action==='入住'?'badge bg-success':'badge bg-secondary';
        rh+=`<div class="d-flex justify-content-between align-items-center py-1 border-bottom small"><span>${r.student_name}</span><span>${r.room_number}</span><span class="${badge}">${r.action}</span><span class="text-muted">${r.action_date}</span></div>`;
    });
    $('#recentRecords').innerHTML=rh||'<p class="text-muted">暂无记录</p>';
}

// ============ 学生管理 ============
async function loadStudents(){
    let q=$('#studentSearch').value,g=$('#studentGenderFilter').value;
    let d=await api(`/api/students?q=${q}&gender=${g}`);
    let h='';
    d.data.forEach(s=>{
        let rm=s.room_number?`<span class="badge bg-info">${s.room_number}</span>`:'<span class="text-muted">未分配</span>';
        h+=`<tr><td>${s.student_no}</td><td><strong>${s.name}</strong></td><td>${s.gender}</td><td>${s.phone||'-'}</td><td>${rm}</td><td>${s.check_in_date||'-'}</td>
        <td>
            <button class="btn btn-outline-success btn-action" onclick="checkInStudent(${s.id},'${s.name}')" title="入住"><i class="bi bi-box-arrow-in-right"></i></button>
            <button class="btn btn-outline-warning btn-action" onclick="editStudent(${s.id})" title="编辑"><i class="bi bi-pencil"></i></button>
            <button class="btn btn-outline-danger btn-action" onclick="deleteStudent(${s.id})" title="退宿"><i class="bi bi-box-arrow-right"></i></button>
        </td></tr>`;
    });
    $('#studentTableBody').innerHTML=h||'<tr><td colspan="7" class="text-center text-muted py-4">暂无学生数据</td></tr>';
}

function showStudentModal(sid=null){
    $('#studentId').value='';$('#studentNo').value='';$('#studentName').value='';$('#studentPhone').value='';$('#studentCheckIn').value='';
    $('#studentModalTitle').textContent='添加学生';
    loadRoomOptions();
    if(sid){
        $('#studentModalTitle').textContent='编辑学生';
        api(`/api/students/${sid}`).then(d=>{
            if(d.data){
                let s=d.data;$('#studentId').value=s.id;$('#studentNo').value=s.student_no;
                $('#studentName').value=s.name;$('#studentGender').value=s.gender;
                $('#studentPhone').value=s.phone||'';
                if(s.check_in_date)$('#studentCheckIn').value=s.check_in_date;
                setTimeout(()=>{if(s.room_id)$('#studentRoom').value=s.room_id;},200);
            }
        });
    }
    studentModal.show();
}

function editStudent(sid){showStudentModal(sid);}

async function saveStudent(){
    let body={
        student_no:$('#studentNo').value.trim(),
        name:$('#studentName').value.trim(),
        gender:$('#studentGender').value,
        phone:$('#studentPhone').value.trim(),
        room_id:$('#studentRoom').value||null,
        check_in_date:$('#studentCheckIn').value||null
    };
    if(!body.student_no||!body.name)return alert('学号和姓名为必填项');
    let sid=$('#studentId').value;
    if(sid){
        await api(`/api/students/${sid}`,{method:'PUT',body});
    }else{
        let r=await api('/api/students',{method:'POST',body});
        if(r.error)return alert(r.error);
    }
    studentModal.hide();
    loadStudents();
    loadRooms();
    loadStats();
}

async function deleteStudent(sid){
    if(!confirm('确定要删除该学生吗？此操作不可撤销。'))return;
    await api(`/api/students/${sid}`,{method:'DELETE'});
    loadStudents();
    loadRooms();
    loadStats();
}

async function checkInStudent(sid,name){
    let rooms=await api('/api/rooms?available_only=1');
    if(!rooms.data.length)return alert('没有可用的宿舍房间，请先添加房间');
    let opts=rooms.data.map(r=>`${r.room_number} (${r.building} ${r.floor}F, 已住${r.occupied_count}/${r.capacity})`).join('\n');
    let rn=prompt(`为 ${name} 分配宿舍，可选房间：\n\n${opts}\n\n请输入房间号：`);
    if(!rn)return;
    let r=await api(`/api/checkin`,{method:'POST',body:{student_id:sid,room_number:rn.trim()}});
    if(r.error)alert(r.error);
    loadStudents();loadRooms();loadStats();loadRecords();
}

// ============ 房间管理 ============
async function loadRooms(){
    let q=$('#roomSearch').value,b=$('#buildingFilter').value;
    let d=await api(`/api/rooms?q=${q}&building=${b}`);
    let h='';
    d.data.forEach(r=>{
        let full=r.occupied_count>=r.capacity;
        let st=full?'<span class="badge badge-room-full">已满</span>':'<span class="badge badge-room-available">可入住</span>';
        h+=`<tr><td><strong>${r.room_number}</strong></td><td>${r.building}</td><td>${r.floor}F</td><td>${r.capacity}</td><td>${r.occupied_count}</td><td>${r.price}</td><td>${st}</td>
        <td>
            <button class="btn btn-outline-info btn-action" onclick="viewRoomStudents(${r.id},'${r.room_number}')" title="查看住宿"><i class="bi bi-eye"></i></button>
            <button class="btn btn-outline-warning btn-action" onclick="editRoom(${r.id})" title="编辑"><i class="bi bi-pencil"></i></button>
            <button class="btn btn-outline-danger btn-action" onclick="deleteRoom(${r.id})" title="删除"><i class="bi bi-trash"></i></button>
        </td></tr>`;
    });
    $('#roomTableBody').innerHTML=h||'<tr><td colspan="8" class="text-center text-muted py-4">暂无房间数据</td></tr>';
}

async function loadBuildingFilter(){
    let d=await api('/api/rooms?building_list=1');
    let h='<option value="">全部楼栋</option>';
    d.buildings.forEach(b=>{h+=`<option value="${b}">${b}</option>`;});
    $('#buildingFilter').innerHTML=h;
}

async function loadRoomOptions(){
    let d=await api('/api/rooms?available_only=1');
    let h='<option value="">暂不分配</option>';
    d.data.forEach(r=>{h+=`<option value="${r.id}">${r.room_number} - ${r.building} ${r.floor}F (${r.occupied_count}/${r.capacity})</option>`;});
    $('#studentRoom').innerHTML=h;
}

function showRoomModal(rid=null){
    $('#roomId').value='';$('#roomNumber').value='';$('#roomBuilding').value='A栋';
    $('#roomFloor').value='1';$('#roomCapacity').value='4';$('#roomPrice').value='800';
    $('#roomModalTitle').textContent='添加房间';
    if(rid){
        $('#roomModalTitle').textContent='编辑房间';
        api(`/api/rooms/${rid}`).then(d=>{
            if(d.data){
                let r=d.data;$('#roomId').value=r.id;$('#roomNumber').value=r.room_number;
                $('#roomBuilding').value=r.building;$('#roomFloor').value=r.floor;
                $('#roomCapacity').value=r.capacity;$('#roomPrice').value=r.price;
            }
        });
    }
    roomModal.show();
}

function editRoom(rid){showRoomModal(rid);}

async function saveRoom(){
    let body={
        room_number:$('#roomNumber').value.trim(),
        building:$('#roomBuilding').value.trim(),
        floor:parseInt($('#roomFloor').value)||1,
        capacity:parseInt($('#roomCapacity').value)||4,
        price:parseFloat($('#roomPrice').value)||0
    };
    if(!body.room_number)return alert('房间号为必填项');
    let rid=$('#roomId').value;
    let r;
    if(rid){
        r=await api(`/api/rooms/${rid}`,{method:'PUT',body});
    }else{
        r=await api('/api/rooms',{method:'POST',body});
    }
    if(r.error)return alert(r.error);
    roomModal.hide();
    loadRooms();
    loadBuildingFilter();
    loadStats();
}

async function deleteRoom(rid){
    if(!confirm('删除房间将同时清空该房间所有学生的住宿信息，确定继续？'))return;
    let r=await api(`/api/rooms/${rid}`,{method:'DELETE'});
    if(r.error)return alert(r.error);
    loadRooms();
    loadStudents();
    loadBuildingFilter();
    loadStats();
}

async function viewRoomStudents(rid,rn){
    let d=await api(`/api/rooms/${rid}/students`);
    let h=d.data.length?d.data.map(s=>`${s.student_no} ${s.name} (${s.gender}) - 入住:${s.check_in_date||'未登记'}`).join('\n'):'该房间暂无学生入住';
    alert(`房间 ${rn} 住宿情况：\n\n${h}`);
}

// ============ 入住记录 ============
async function loadRecords(){
    let q=$('#recordSearch').value;
    let d=await api(`/api/check_records?q=${q}`);
    let h='';
    d.data.forEach(r=>{
        let badge=r.action==='入住'?'badge bg-success':'badge bg-secondary';
        h+=`<tr><td>${r.action_date}</td><td>${r.student_name}</td><td>${r.room_number}</td><td><span class="${badge}">${r.action}</span></td></tr>`;
    });
    $('#recordTableBody').innerHTML=h||'<tr><td colspan="4" class="text-center text-muted py-4">暂无记录</td></tr>';
}

// ============ 搜索监听 ============
$('#studentSearch').addEventListener('input',loadStudents);
$('#studentGenderFilter').addEventListener('change',loadStudents);
$('#roomSearch').addEventListener('input',loadRooms);
$('#buildingFilter').addEventListener('change',loadRooms);
$('#recordSearch').addEventListener('input',loadRecords);
</script>
</body>
</html>"""

@app.route("/")
def index():
    return render_template_string(HTML)

# ==================== API - Stats ====================
@app.route("/api/stats")
def api_stats():
    db = get_db()
    rooms = db.execute("SELECT COUNT(*) as cnt, COALESCE(SUM(capacity),0) as beds FROM rooms").fetchone()
    students = db.execute("SELECT COUNT(*) as cnt FROM students WHERE room_id IS NOT NULL").fetchone()
    buildings = db.execute("""
        SELECT building, COUNT(*) as room_count, COALESCE(SUM(capacity),0) as capacity,
               COALESCE((SELECT COUNT(*) FROM students WHERE students.room_id IN (SELECT id FROM rooms r2 WHERE r2.building=rooms.building)),0) as occupied
        FROM rooms GROUP BY building ORDER BY building
    """).fetchall()
    rate = round(students["cnt"] / rooms["beds"] * 100, 1) if rooms["beds"] > 0 else 0
    return jsonify({
        "total_rooms": rooms["cnt"],
        "occupied_count": students["cnt"],
        "total_beds": rooms["beds"],
        "rate": rate,
        "buildings": [{"building": b["building"], "capacity": b["capacity"], "occupied": b["occupied"]} for b in buildings]
    })

# ==================== API - Students ====================
@app.route("/api/students")
def api_students():
    db = get_db()
    q = request.args.get("q", "")
    gender = request.args.get("gender", "")
    sql = "SELECT s.*, r.room_number FROM students s LEFT JOIN rooms r ON s.room_id=r.id WHERE 1=1"
    params = []
    if q:
        sql += " AND (s.name LIKE ? OR s.student_no LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    if gender:
        sql += " AND s.gender=?"
        params.append(gender)
    sql += " ORDER BY s.id DESC"
    rows = db.execute(sql, params).fetchall()
    return jsonify({"data": [dict(r) for r in rows]})

@app.route("/api/students/<int:sid>")
def api_student_get(sid):
    db = get_db()
    row = db.execute("SELECT s.*, r.room_number FROM students s LEFT JOIN rooms r ON s.room_id=r.id WHERE s.id=?", (sid,)).fetchone()
    return jsonify({"data": dict(row) if row else None})

@app.route("/api/students", methods=["POST"])
def api_student_add():
    db = get_db()
    data = request.json
    if not data.get("student_no") or not data.get("name"):
        return jsonify({"error": "学号和姓名不能为空"}), 400
    existing = db.execute("SELECT id FROM students WHERE student_no=?", (data["student_no"],)).fetchone()
    if existing:
        return jsonify({"error": "该学号已存在"}), 400
    room_id = data.get("room_id")
    if room_id:
        room = db.execute("SELECT capacity, (SELECT COUNT(*) FROM students WHERE room_id=?) as cnt FROM rooms WHERE id=?", (room_id, room_id)).fetchone()
        if room and room["cnt"] >= room["capacity"]:
            return jsonify({"error": "该房间已满"}), 400
        db.execute("UPDATE students SET room_id=NULL WHERE room_id=?", (room_id,))
    db.execute("INSERT INTO students (name, student_no, gender, phone, room_id, check_in_date) VALUES (?,?,?,?,?,?)",
               (data["name"], data["student_no"], data.get("gender", "男"), data.get("phone", ""), room_id, data.get("check_in_date")))
    sid = db.execute("SELECT last_insert_rowid()").fetchone()[0]
    if room_id:
        db.execute("INSERT INTO check_records (student_id, student_name, room_number, action, action_date) VALUES (?,?, (SELECT room_number FROM rooms WHERE id=?), '入住', ?)",
                   (sid, data["name"], room_id, data.get("check_in_date", str(date.today()))))
    db.commit()
    return jsonify({"data": {"id": sid}})

@app.route("/api/students/<int:sid>", methods=["PUT"])
def api_student_update(sid):
    db = get_db()
    data = request.json
    old = db.execute("SELECT room_id FROM students WHERE id=?", (sid,)).fetchone()
    if not old:
        return jsonify({"error": "学生不存在"}), 404
    room_id = data.get("room_id")
    if room_id:
        room = db.execute("SELECT capacity, (SELECT COUNT(*) FROM students WHERE room_id=? AND id!=?) as cnt FROM rooms WHERE id=?", (room_id, sid, room_id)).fetchone()
        if room and room["cnt"] >= room["capacity"]:
            return jsonify({"error": "该房间已满"}), 400
    db.execute("UPDATE students SET name=?, student_no=?, gender=?, phone=?, room_id=?, check_in_date=? WHERE id=?",
               (data["name"], data["student_no"], data.get("gender","男"), data.get("phone",""), room_id, data.get("check_in_date"), sid))
    if room_id and room_id != old["room_id"]:
        db.execute("INSERT INTO check_records (student_id, student_name, room_number, action, action_date) VALUES (?,?, (SELECT room_number FROM rooms WHERE id=?), '入住', ?)",
                   (sid, data["name"], room_id, data.get("check_in_date", str(date.today()))))
    db.commit()
    return jsonify({"data": {"id": sid}})

@app.route("/api/students/<int:sid>", methods=["DELETE"])
def api_student_delete(sid):
    db = get_db()
    student = db.execute("SELECT s.name, r.room_number FROM students s LEFT JOIN rooms r ON s.room_id=r.id WHERE s.id=?", (sid,)).fetchone()
    if student and student["room_number"]:
        db.execute("INSERT INTO check_records (student_id, student_name, room_number, action, action_date) VALUES (?,?,?,'退宿',?)",
                   (sid, student["name"], student["room_number"], str(date.today())))
    db.execute("DELETE FROM students WHERE id=?", (sid,))
    db.commit()
    return jsonify({"data": "ok"})

# ==================== API - Check-in ====================
@app.route("/api/checkin", methods=["POST"])
def api_checkin():
    db = get_db()
    data = request.json
    student = db.execute("SELECT * FROM students WHERE id=?", (data["student_id"],)).fetchone()
    if not student:
        return jsonify({"error": "学生不存在"}), 404
    room = db.execute("SELECT * FROM rooms WHERE room_number=?", (data["room_number"],)).fetchone()
    if not room:
        return jsonify({"error": "房间不存在"}), 404
    cnt = db.execute("SELECT COUNT(*) as cnt FROM students WHERE room_id=?", (room["id"],)).fetchone()["cnt"]
    if cnt >= room["capacity"]:
        return jsonify({"error": "该房间已满"}), 400
    db.execute("UPDATE students SET room_id=?, check_in_date=? WHERE id=?", (room["id"], str(date.today()), data["student_id"]))
    db.execute("INSERT INTO check_records (student_id, student_name, room_number, action, action_date) VALUES (?,?,?,'入住',?)",
               (student["id"], student["name"], room["room_number"], str(date.today())))
    db.commit()
    return jsonify({"data": "ok"})

@app.route("/api/checkout", methods=["POST"])
def api_checkout():
    db = get_db()
    data = request.json
    student = db.execute("SELECT s.*, r.room_number FROM students s LEFT JOIN rooms r ON s.room_id=r.id WHERE s.id=?", (data["student_id"],)).fetchone()
    if not student:
        return jsonify({"error": "学生不存在"}), 404
    db.execute("UPDATE students SET room_id=NULL, check_in_date=NULL WHERE id=?", (data["student_id"],))
    db.execute("INSERT INTO check_records (student_id, student_name, room_number, action, action_date) VALUES (?,?,?,'退宿',?)",
               (student["id"], student["name"], data.get("room_number", ""), str(date.today())))
    db.commit()
    return jsonify({"data": "ok"})

# ==================== API - Rooms ====================
@app.route("/api/rooms")
def api_rooms():
    db = get_db()
    q = request.args.get("q", "")
    building = request.args.get("building", "")
    available_only = request.args.get("available_only", "")
    building_list = request.args.get("building_list", "")
    if building_list:
        rows = db.execute("SELECT DISTINCT building FROM rooms ORDER BY building").fetchall()
        return jsonify({"buildings": [r["building"] for r in rows]})
    sql = "SELECT r.*, (SELECT COUNT(*) FROM students WHERE room_id=r.id) as occupied_count FROM rooms r WHERE 1=1"
    params = []
    if q:
        sql += " AND r.room_number LIKE ?"
        params.append(f"%{q}%")
    if building:
        sql += " AND r.building=?"
        params.append(building)
    if available_only:
        sql += " AND (SELECT COUNT(*) FROM students WHERE room_id=r.id) < r.capacity"
    sql += " ORDER BY r.building, r.floor, r.room_number"
    rows = db.execute(sql, params).fetchall()
    return jsonify({"data": [dict(r) for r in rows]})

@app.route("/api/rooms/<int:rid>")
def api_room_get(rid):
    db = get_db()
    row = db.execute("SELECT r.*, (SELECT COUNT(*) FROM students WHERE room_id=r.id) as occupied_count FROM rooms r WHERE r.id=?", (rid,)).fetchone()
    return jsonify({"data": dict(row) if row else None})

@app.route("/api/rooms", methods=["POST"])
def api_room_add():
    db = get_db()
    data = request.json
    if not data.get("room_number"):
        return jsonify({"error": "房间号不能为空"}), 400
    existing = db.execute("SELECT id FROM rooms WHERE room_number=?", (data["room_number"],)).fetchone()
    if existing:
        return jsonify({"error": "该房间号已存在"}), 400
    db.execute("INSERT INTO rooms (room_number, building, floor, capacity, price) VALUES (?,?,?,?,?)",
               (data["room_number"], data.get("building","A栋"), data.get("floor",1), data.get("capacity",4), data.get("price",800)))
    db.commit()
    return jsonify({"data": {"id": db.execute("SELECT last_insert_rowid()").fetchone()[0]}})

@app.route("/api/rooms/<int:rid>", methods=["PUT"])
def api_room_update(rid):
    db = get_db()
    data = request.json
    db.execute("UPDATE rooms SET room_number=?, building=?, floor=?, capacity=?, price=? WHERE id=?",
               (data["room_number"], data.get("building","A栋"), data.get("floor",1), data.get("capacity",4), data.get("price",800), rid))
    db.commit()
    return jsonify({"data": "ok"})

@app.route("/api/rooms/<int:rid>", methods=["DELETE"])
def api_room_delete(rid):
    db = get_db()
    students = db.execute("SELECT id, name FROM students WHERE room_id=?", (rid,)).fetchall()
    for s in students:
        db.execute("INSERT INTO check_records (student_id, student_name, room_number, action, action_date) VALUES (?,(SELECT name FROM students WHERE id=?),?,'退宿',?)",
                   (s["id"], s["id"], dict(db.execute("SELECT room_number FROM rooms WHERE id=?", (rid,)).fetchone())["room_number"], str(date.today())))
    db.execute("UPDATE students SET room_id=NULL, check_in_date=NULL WHERE room_id=?", (rid,))
    db.execute("DELETE FROM rooms WHERE id=?", (rid,))
    db.commit()
    return jsonify({"data": "ok"})

@app.route("/api/rooms/<int:rid>/students")
def api_room_students(rid):
    db = get_db()
    rows = db.execute("SELECT * FROM students WHERE room_id=? ORDER BY check_in_date", (rid,)).fetchall()
    return jsonify({"data": [dict(r) for r in rows]})

# ==================== API - Check Records ====================
@app.route("/api/check_records")
def api_check_records():
    db = get_db()
    q = request.args.get("q", "")
    limit = request.args.get("limit", "")
    sql = "SELECT * FROM check_records WHERE 1=1"
    params = []
    if q:
        sql += " AND (student_name LIKE ? OR room_number LIKE ?)"
        params += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY id DESC"
    if limit:
        sql += f" LIMIT {int(limit)}"
    rows = db.execute(sql, params).fetchall()
    return jsonify({"data": [dict(r) for r in rows]})

if __name__ == "__main__":
    init_db()
    print("\n=== Dormitory Management System Started: http://127.0.0.1:5000 ===\n")
    app.run(debug=True, port=5000)
