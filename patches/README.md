# Áp các thay đổi của repo này lên một bản Horizon khác

Hướng dẫn build image Kolla từ Horizon `stable/2026.1` và bộ patch này:
[BUILD-KOLLA.md](BUILD-KOLLA.md).

Nhánh MyCloud của repo này = nhánh `stable/<nhánh>` của Horizon upstream + vài commit
(theme MyCloud, tính năng usage theo Availability Zone). Muốn mang các thay đổi đó sang
một cây Horizon khác (nhánh khác, bản đã vá riêng…) thì dùng **bộ patch trong thư mục
này**: diff nội dung giữa commit upstream làm gốc và `HEAD`, tách theo từng mối quan tâm.

---

## 1. Bộ patch

| Patch | Nội dung | Phạm vi |
|---|---|---|
| `01-theme-mycloud.patch` | Theme MyCloud gốc: scss, template override, font woff2, logo MyCloud ở top bar và trang login gốc | **Chỉ file mới** trong `openstack_dashboard/themes/mycloud/` |
| `02-core-theme-integration.patch` | sửa core `templates/_stylesheets.html` + `horizon/utils/scss_filter.py` (CSS đúng theme khi đổi theme với offline compress, kèm test và release note), JS của theme `static/dashboard/js/mycloud-theme.js` + `enabled/_9030_mycloud_theme.py` (nạp nó qua `ADD_JS_FILES`), đăng ký theme trong `defaults.py` (kèm giá trị mặc định `OVERVIEW_SHOW_AZ_USAGE = False`), `templatetags/mycloud_filters.py` (nhãn dịch + dữ liệu JSON cho JS của theme), `test/unit/test_static_assets.py`, `test/unit/test_mycloud_filters.py`, `_icons.scss` (giữ `fa-spin` chạy sau khi lên Font Awesome 6) | Core — nhỏ, chỉ thêm |
| `03-feature-az-usage.patch` | Usage theo Availability Zone ở Project Overview: `usage/az.py`, template `_az_limit_summary.html`, view + tests Overview, `_quota.scss`, tài liệu `OVERVIEW_SHOW_AZ_USAGE` trong `doc/source/configuration/settings.rst`, release note | Core — chủ yếu thêm |

**Thứ tự apply: 01 → 03.** Template của theme (01) dùng template tag ở 02, nên áp đủ cả
ba. 03 tự chạy được khi thiếu 02 (view mặc định coi `OVERVIEW_SHOW_AZ_USAGE` là `False`).

Trang login FPT Telecom là patch tùy chọn `mycloud-2026.1-r1-f-login.patch` trong
thư mục này. File được `.gitignore`, nên khi clone repo phải chép riêng vào đây.
Áp patch login sau 01–03 nếu cần giao diện FPT; `apply.sh` chỉ áp các file `0*.patch`.
Cách chép và áp patch login nằm trong [BUILD-KOLLA.md](BUILD-KOLLA.md).

Không còn patch "fix" riêng: các fix trunk port và tìm volume theo UUID đã có sẵn trong
upstream của nhánh gốc. Nếu cây đích là bản cũ chưa có các fix đó, lấy chúng từ upstream
(cherry-pick commit upstream), không mang theo bộ patch này.

---

## 2. Cách apply — dùng `apply.sh` (khuyến nghị)

```bash
git clone https://opendev.org/openstack/horizon.git
cd horizon && git checkout stable/<nhánh>

# 1) Thử trước, KHÔNG đụng gì vào cây
/đường/dẫn/horizon-az/patches/apply.sh --check .

# 2) Apply thật (tự verify sau khi xong)
/đường/dẫn/horizon-az/patches/apply.sh .

# 3) Gỡ ra nếu cần
/đường/dẫn/horizon-az/patches/apply.sh --revert .
```

Script tự lo:

- **`core.longpaths`** — Horizon có path vượt 260 ký tự của Windows; thiếu nó thì
  `git apply` lỗi `Filename too long`. Script luôn bật sẵn.
- **Chặn nhầm thư mục** — kiểm tra đúng là cây Horizon + repo git rồi mới chạy.
- **Manifest** — mỗi patch do script áp thành công được ghi (theo thứ tự, kèm sha256
  của file patch) vào `<cây horizon>/.mycloud-patches.applied`, **ngay sau từng
  patch**, ghi atomic (file tạm + đổi tên). Không ghi được manifest thì dừng, báo
  trạng thái không xác định, thoát `1`.
- **Idempotent** — patch nào đã có trong cây thì `SKIP`, chạy lại nhiều lần vô hại.
  (Phát hiện bằng reverse-apply thử: gỡ ngược được nghĩa là nội dung đã nằm trong cây.)
  Patch đã có sẵn từ trước mà script không áp thì **không** ghi vào manifest.
- **Revert an toàn** — `--revert` chỉ gỡ các patch có trong manifest, theo **thứ tự
  ngược**, cập nhật manifest sau từng patch gỡ xong; không đụng tới nội dung đã có
  trong cây trước khi chạy script. Trước khi gỡ, sha256 của file patch phải khớp với
  lúc áp (patch đã sinh lại thì dừng, thoát `1`). Gặp lỗi đầu tiên là dừng, các patch
  còn lại vẫn nằm trong manifest. Không có manifest thì báo lỗi và không làm gì.
- **Fallback 3-way** — plain apply trượt thì tự thử `--3way`, và nhắc tìm marker `<<<<`.
- **Verify sau apply** — file chính của theme có mặt, `mycloud` đã vào
  `AVAILABLE_THEMES`, `py_compile` các file Python bị chạm, **quét marker xung đột**.
- **Trạng thái dở dang** — apply hoặc revert chỉ thành công một phần thì in rõ patch nào
  đang được áp và thoát với mã `1` (dùng được trong CI). Sạch thì thoát `0`.

### Nếu không muốn dùng script

```bash
git -c core.longpaths=true apply /path/to/patches/0*.patch
```

### Khi một patch xung đột

```bash
# trong cây Horizon đích
git apply --3way /đường/dẫn/horizon-az/patches/03-feature-az-usage.patch   # để lại marker <<<< >>>>
git apply --reject /đường/dẫn/horizon-az/patches/03-feature-az-usage.patch # sinh file .rej để soi
find . -name "*.rej"
```

---

## 3. Sau khi apply — việc phải làm để theme lên

Apply patch xong theme **chưa tự hiện**.

### 3.0 Đưa file của patch vào git trước khi build (bắt buộc khi build bằng pip / pbr)

Các file **mới** do patch thêm vào (`openstack_dashboard/themes/mycloud/**`,
`mycloud-theme.js`, template, test, …) là file **untracked**. pbr (setup của Horizon) chỉ
đóng gói file mà `git ls-files` biết. Vì vậy `pip install` / `kolla-build` (`type = local`)
/ sdist từ cây vừa apply vẫn chạy xanh, nhưng **thiếu toàn bộ template / static / SCSS
của theme**. Chỉ file `.py` mới và file sửa vẫn vào gói; đây là lỗi đã gặp thật khi build
từ upstream sạch.

Ngay sau `apply.sh`, trước khi build:

```bash
cd /path/to/horizon
git add -A -- . ':!.mycloud-patches.applied'   # hoặc commit trên một nhánh riêng
git status --short | wc -l                     # số file trong 3 patch + 1 (67 ở bản hiện tại)
git status --short | grep '^??'                # chỉ còn: ?? .mycloud-patches.applied
git diff --cached --stat | tail -1             # số file = số file trong 3 patch (66 ở bản hiện tại)
```

Chỉ đưa vào index, không commit, nên HEAD vẫn là commit upstream; version của pbr
(`25.7.x.devN`, `git_version`) vẫn theo upstream.

Kiểm trong image / venv sau khi build:

```bash
pip show horizon | grep Version
D=$(python -c 'import openstack_dashboard, os; print(os.path.dirname(openstack_dashboard.__file__))')
ls $D/themes/mycloud                            # phải có static/ và templates/
ls $D/static/dashboard/js/mycloud-theme.js
```

**Build xanh mà không có `themes/mycloud/` chính là triệu chứng của việc quên bước này.**

### 3.1 Đăng ký / chọn theme
`defaults.py` (patch 02) **đăng ký** `mycloud` vào `AVAILABLE_THEMES`, mặc định vẫn là
`default`. Muốn MyCloud là mặc định, thêm vào `local_settings.py`:

```python
DEFAULT_THEME = 'mycloud'
```
(hoặc để user tự đổi trong theme picker ở user menu). Nếu deployment tự đặt
`AVAILABLE_THEMES` trong `local_settings.py` thì phải thêm
`('mycloud', 'MyCloud', 'themes/mycloud')` vào đó.

### 3.2 Static files — giữ nguyên offline compress
JS của theme (`openstack_dashboard/static/dashboard/js/mycloud-theme.js`) được thêm vào
bundle JS chung của Horizon bằng
`openstack_dashboard/enabled/_9030_mycloud_theme.py` (`ADD_JS_FILES`), nên được nạp
với mọi theme; script tự thoát ngay nếu trang không do theme MyCloud render. SCSS nằm
trong bundle CSS của theme.

> **`ADD_JS_FILES` là cách duy nhất an toàn với offline compress để theme thêm JS.**
> Offline compress sinh mỗi khối `{% compress %}` một lần theo **tên template**; nếu
> theme override `horizon/_scripts.html` (hay bất kỳ template nào có `{% compress %}`)
> thì bundle của các theme khác không được sinh → đổi theme là HTTP 500
> (`OfflineGenerationError ... missing from offline manifest`).
>
> File JS nằm trong static của chính `openstack_dashboard` (`dashboard/js/`), không
> nằm trong static của theme: static của theme chỉ được collect cho theme có trong
> `AVAILABLE_THEMES` (và unit test không collect), nên `ADD_JS_FILES` phải trỏ tới chỗ
> mọi cấu hình đều phục vụ. Muốn tắt hẳn thì đặt bản copy của file enabled trong
> `openstack_dashboard/local/enabled/` với `DISABLED = True`.

**Không cần tắt `COMPRESS_OFFLINE`.** Chỉ cần sinh lại static bằng đúng settings mà
server dùng:

```bash
python manage.py collectstatic --noinput
python manage.py compress --force        # khi COMPRESS_OFFLINE = True
```

Image Kolla chạy sẵn `collectstatic` + `compress` lúc container khởi động, nên với Kolla
chỉ cần build image từ cây đã áp patch (`[horizon] type = git` trỏ vào repo/nhánh này,
hoặc cài từ tarball cây đã áp patch) rồi deploy lại.

### 3.3 Khởi động lại
Django cache template trong RAM: đổi template thì **phải restart** Horizon
(`docker restart horizon` hoặc reload web server). Chỉ `collectstatic` là chưa đủ.

### 3.4 Usage theo AZ là tùy chọn
`OVERVIEW_SHOW_AZ_USAGE` mặc định `False`. Bật trong `local_settings.py` nếu cần;
khi bật, mỗi lần mở Overview sẽ liệt kê toàn bộ server (mọi trang), volume và snapshot
của project. Chi tiết: `doc/source/configuration/settings.rst`.

---

## 4. Lưu ý khi sửa `_styles.scss`

- Data-URI (`url("data:image/svg+xml,...")`) để **literal ngay tại chỗ dùng**, không gán
  vào biến scss. Biến scss chỉ dùng cho giá trị đơn giản (hex màu, px, shadow).
- Đường dẫn font/ảnh trong scss tính theo file `dashboard/scss/` mà Horizon compile
  (`../../themes/mycloud/...`) hoặc dùng `$static_url`; không dùng đường dẫn tương đối
  theo thư mục theme.
- Sau khi sửa, compile thử cả theme `mycloud` lẫn `default` bằng
  `python manage.py compress --force` với `COMPRESS_OFFLINE = True`.

---

## 5. Sinh lại patch sau khi có thay đổi mới

Neo bằng **SHA cụ thể** của commit upstream làm gốc (commit cuối của
`upstream/stable/<nhánh>` mà nhánh MyCloud dựa lên), không dùng `FETCH_HEAD`.

```bash
cd horizon-az
UP=<sha-upstream-gốc>          # ví dụ: git merge-base HEAD upstream/stable/<nhánh>

git diff --binary $UP HEAD -- openstack_dashboard/themes/mycloud \
  > patches/01-theme-mycloud.patch

git diff $UP HEAD -- \
  openstack_dashboard/enabled/_9030_mycloud_theme.py \
  openstack_dashboard/templates/_stylesheets.html \
  horizon/utils/scss_filter.py \
  horizon/test/unit/utils/test_scss_filter.py \
  releasenotes/notes/theme-switch-offline-compress-6b1d4e2a9c7f3058.yaml \
  openstack_dashboard/static/dashboard/js/mycloud-theme.js \
  openstack_dashboard/defaults.py \
  openstack_dashboard/templatetags/mycloud_filters.py \
  openstack_dashboard/test/unit/test_static_assets.py \
  openstack_dashboard/test/unit/test_mycloud_filters.py \
  openstack_dashboard/static/dashboard/scss/components/_icons.scss \
  > patches/02-core-theme-integration.patch

git diff $UP HEAD -- \
  openstack_dashboard/usage/az.py \
  horizon/templates/horizon/common/_az_limit_summary.html \
  openstack_dashboard/dashboards/project/overview/ \
  openstack_dashboard/static/dashboard/scss/components/_quota.scss \
  doc/source/configuration/settings.rst \
  releasenotes/notes/overview-az-usage-3f9c2a7d41e6b508.yaml \
  > patches/03-feature-az-usage.patch

# Mọi file đổi so với upstream phải thuộc đúng một patch (ngoài patches/):
git diff --stat $UP HEAD -- . ':!patches'
```

**Lưu ý:**
- `--binary` là **bắt buộc** cho patch 01 (font woff2). Thiếu nó → font hỏng.
- Không đưa `doc/source/locale/*.po` hay file upstream trôi đi vào patch.

### Tự kiểm chứng patch trên một nhánh khác

```bash
git fetch https://opendev.org/openstack/horizon.git stable/<nhánh>
SHA=$(git rev-parse FETCH_HEAD)          # dùng ngay, đừng để lệnh git khác chen vào
mkdir -p /tmp/hz && git archive $SHA | tar -x -C /tmp/hz
cd /tmp/hz && git init -q . && git -c core.longpaths=true add -A
git -c core.longpaths=true -c user.email=t@t -c user.name=t commit -qm base

/đường/dẫn/horizon-az/patches/apply.sh --check /tmp/hz
```

---

## 6. Phạm vi thay đổi core

Phần lớn thay đổi nằm gọn trong `themes/mycloud/` — file mới hoàn toàn, gỡ ra là về
Horizon gốc. Phần core chỉ **thêm**; không còn sửa template/cấu hình core để phục vụ
riêng theme (panel Overview vẫn ở nhóm `compute`, template Application Credentials là
bản upstream — theme chỉ thêm CSS theo id form upstream, không override template).

Ảnh hưởng tới mọi theme, cần biết khi apply cho môi trường không dùng MyCloud:

- `templates/_stylesheets.html` — **sửa lỗi core, nên gửi upstream**: khối
  `{% compress css %}` của SCSS có nội dung giống nhau cho mọi theme nên manifest
  offline chỉ giữ CSS của một theme; đổi theme (cookie) vẫn ra CSS cũ. Thêm
  `data-theme="{{ THEME }}"` (THEME do `{% current_theme %}` đặt lúc chạy và do
  context offline đặt cho từng theme) để mỗi theme có key riêng; và
  `horizon/utils/scss_filter.py` compile từng bundle theo theme trong `data-theme`
  (lệnh compress không giữ `themes._local.theme` theo từng context, nên trước đó
  mọi key đều chứa CSS của DEFAULT_THEME).

0. `enabled/_9030_mycloud_theme.py` — `mycloud-theme.js` nằm trong bundle JS chung của mọi
   theme (tự thoát khi không phải trang MyCloud).

1. `static/dashboard/scss/components/_icons.scss` — thêm `@keyframes fa-spin` global
   (vá spinner sau khi lên Font Awesome 6; chỉ bỏ khi đã kiểm spinner của theme default
   vẫn quay).
2. Panel usage theo AZ ở Project Overview — chỉ hiện khi bật `OVERVIEW_SHOW_AZ_USAGE`.

---

## 7. Hạn chế đã biết của theme (giữ DOM upstream)

Theme chỉ đổi CSS / template override / decorator JS, không đổi DOM của widget
upstream. Vì vậy còn các hạn chế sau:

- **Themable radio** (`horizon/common/fields/_themable_radiobutton.html`): upstream ẩn
  `input[type=radio]` bằng `display: none` rồi vẽ nút tròn trên `label`. Theme vẽ lại
  nút tròn (viền control, chọn = accent), nhưng input bị ẩn không nhận focus nên
  **không có vòng focus-visible** cho nhóm radio này; muốn có phải sửa template
  upstream (input ẩn kiểu visually-hidden thay cho `display: none`).
- **User Data trong trang chi tiết Instance**
  (`project/instances/templates/instances/_detail_overview.html`): giá trị nằm trong
  một `<dd>` thường, không class/id riêng. Không có selector ổn định để giới hạn chiều
  cao + cuộn riêng ô này (chọn theo vị trí hay theo chữ dịch của `<dt>` đều dễ gãy),
  nên theme chỉ cho chữ xuống dòng (`overflow-wrap: anywhere` cho mọi `dd`), không
  đặt `max-height`.
- **Ô tên có inline-edit** (`horizon/common/_data_table_cell.html`: link nằm trong
  `.table_cell_wrapper > .table_cell_data_wrapper`, nút bút chì riêng): không khớp
  `td.anchor > a`, nên **không có ellipsis và không có title** của theme; ô vẫn theo
  upstream (chữ xuống dòng, chừa 35px bên phải cho bút chì). Trong cây này không
  dashboard nào bật `update_action`, nhưng plugin có thể bật.
- **Tên host ở Admin › Hypervisors**: template của theme (từ r20, trước đó là JS) bọc
  link tên host cùng chấm trạng thái trong `.mc-hv-host`, nên link không còn là con
  trực tiếp của `td.anchor` → cũng không có ellipsis/title của theme (tên host xuống
  dòng).
- **Cột tên = cột có link đầu tiên của hàng**: Horizon gắn class `anchor` cho mọi
  `Column(link=...)`; theme chỉ coi cột `anchor` đầu tiên là cột tên (rộng ưu tiên
  280px, tối thiểu 120px, ellipsis), các cột `anchor` sau (ví dụ Group, Encrypted
  của Volumes) hiển thị như ô thường. Bảng nào có cột link khác đứng trước cột tên
  thì cột đó nhận cách hiển thị của cột tên.
  Ví dụ đã biết: Admin › Flavors — cột link đầu tiên là Metadata (extra specs,
  `admin/flavors/tables.py`), không phải Flavor Name (cột tên không có link).
- **Cửa sổ 1200–1279px của bảng Instances**: Admin › Instances giữ đủ cột (Power State
  không xem được ở chỗ nào khác) và cuộn ngang trong card, như Admin › Flavors. Đo trên
  lab (20 hàng): 1200px bảng rộng hơn card 76px, 1240px 36px, từ 1280px vừa card; trang
  không cuộn ngang. Mọi cột đã ở bề rộng tối thiểu của nội dung: cho cột Project co giãn
  như Host (rộng hơn 19px) hay cho Power State / tiêu đề xuống dòng (không đổi) đều
  không đủ, cho Flavor xuống dòng thì tên bị gãy giữa chữ. Nút caret Actions ở 1200px
  phải cuộn ngang trong card mới thấy; menu thao tác theo quy tắc "bảng đang cuộn trong
  card" bên dưới. Project › Instances vừa card ở cả 1200px và 1240px. Bậc ẩn cột của
  Admin › Instances: dưới 1600px ẩn Image Name; 1200–1439px ẩn thêm Task;
  1200–1365px ẩn thêm Age. Host co giãn, tên dài bị "…" và có title đầy đủ.
- **Cột của Project / Admin › Volumes theo bề rộng**: 1200–1365px ẩn Bootable,
  Encrypted và Group; 1366–1439px ẩn Bootable và Encrypted; từ 1440px đủ cột. Các giá
  trị này vẫn xem được ở trang chi tiết volume. Mỗi cột chỉ bị ẩn khi ô tiêu đề ở đúng
  vị trí mang đúng tên cột (`th[data-mc-col]`), như Security Groups bên dưới.
- **Security Groups và Admin › Networks ở 1200–1279px**: ẩn cột Security Group ID (có
  trong tiêu đề trang chi tiết security group) và cột External (có ở trang tổng quan
  network). Rule chỉ áp khi ô tiêu đề ở đúng vị trí mang đúng tên cột (`th[data-mc-col]`),
  nên khi Horizon bỏ bớt cột vì thiếu extension API thì không ẩn nhầm cột khác.
- **Các bảng khác ở 1200–1439px (r16)**: Load Balancers (Angular) cuộn ngang trong card
  tới 1439px (menu thao tác dài cuộn cùng card); Hypervisors: 3 cột meter hẹp lại còn
  170px ở 1200–1365px (vẫn đủ số), nếu chưa vừa thì cuộn trong card; tab Compute Host
  giữ đủ cột, cột Updated At xuống dòng ở 1200–1279px; Admin › Flavors giữ đủ cột (Swap
  không xem được ở chỗ nào khác) và cuộn ngang trong card ở 1200–1279px; Metadata
  Definitions: cột Description có bề rộng ưu tiên 280px, tối thiểu 160px và xuống dòng
  từ 1200px.
- **Menu thao tác trong bảng đang cuộn trong card** (bảng Django tới 1199px, Admin ›
  Flavors và Admin › Instances 1200–1279px): phần tử cha cắt/cuộn nội dung (`overflow` khác `visible`) cũng cắt theo
  chiều dọc, nên khoảng trống phía trên chỉ tính tới mép trên card. Menu của hàng chỉ mở
  lên khi vừa dưới mép đó (chiều cao cắt còn tối thiểu 160px); nếu không thì mở xuống và
  cuộn cùng card. Menu của bảng Angular (Load Balancers, cuộn trong card tới 1439px) mở
  xuống như Bootstrap mặc định.
- **Bảng cuộn trong card tới 1199px**: dưới 1200px (khi bậc ẩn cột chưa áp dụng và
  sidebar 265px vẫn còn ở 992–1199px), bảng rộng cuộn ngang trong card thay vì làm cả
  trang cuộn. Menu thao tác của bảng ngắn (1–2 hàng) mà dài hơn card thì cuộn cùng card,
  như trên điện thoại.
- **Phạm vi reduced-motion**: `prefers-reduced-motion: reduce` đặt về 0 / `none` các
  chuyển động trang trí đã đi qua token `--mc-motion-*` / `--mc-skel-name` (hover,
  chevron, meter, menu, toast, skeleton, login). Spinner đang tải là chỉ báo trạng thái
  nên **vẫn xoay** như Horizon gốc (nhiều máy Windows/RDP tắt "Show animations" nên
  trình duyệt báo reduce; spinner đứng im trông như treo). Drawer sidebar ≤991px trượt
  bằng `transform` theo token `--mc-motion-enter` (về 0 khi reduce, r19). Toolbar bảng
  Angular hiện ngay, không còn cửa sổ chờ (r19). Chưa phủ (kế thừa Horizon, giữ):
  backdrop sidebar .3s trong `_sidebar.scss`, progress bar trong `_progress_bars.scss`,
  `fadeIn`/`fadeOut` của `horizon.messages.js`.
- **Tải trang không nhảy bố cục (r19)**: bậc ẩn cột của Instances / Volumes khóa theo chính
  bảng (`th[data-mc-col="tenant"]` do template render phía server: có cột Project là bảng
  admin), không theo class `body` mà script gắn sau lần vẽ đầu; sidebar Project / Admin
  (và Identity khi có Admin) mở sẵn bằng CSS theo id `#sidebar-accordion-*` và
  `aria-controls` của Horizon, `#sidebar` giữ chỗ thanh cuộn (`scrollbar-gutter: stable`);
  hàng toolbar của bảng Angular giữ sẵn chiều cao ô tìm kiếm (38px) khi có thanh tìm kiếm
  hoặc batch actions; bảng Angular rỗng (cũng là lúc đang tải) giữ hàng đếm "Displaying N
  items" và ô select-all / expander (chỉ ẩn nội dung), hàng "No items to display." bị bỏ ngay
  khi có hàng dữ liệu. Bảng Angular rỗng thật sự vì vậy có hàng "Displaying 0 items" ở trên
  (Horizon cũng hiện hàng đếm này, ở cả trên và dưới bảng) và ô đầu trống; ô đầu trống và
  việc bỏ hàng đếm phía dưới là cách trình bày riêng của theme (chủ đích), Horizon chỉ vẽ ô
  select-all khi bảng bật `config.selectAll`. Nếu bảng rỗng rộng hơn card thì cuộn ngang
  trong card (Clusters ở 1200px). Dưới 768px ô tìm kiếm của bảng Angular có hàng riêng rộng
  hết khung, nút batch nằm dưới và xuống dòng nếu không vừa. Đo trên lab r18b (CLS khi tải, 1366×768): Instances 0.27, Admin
  Instances 0.29, Volumes 0.21, Images 0.23, Key Pairs 0.26, Hypervisors 0.14, Overview
  0.09–0.13; theme default 0.02–0.10. Sau r19 (3 lượt đo): Overview 0.000–0.003, Instances 0.022–0.049,
  Admin Instances 0.041, Volumes 0.020–0.050, Hypervisors 0.027–0.061, Images 0.013–0.033,
  Key Pairs 0.006; toolbar Angular hiện sau 7–12 ms (r18b: 354–959 ms). Phần còn lại ở
  Instances / Volumes là bảng Django vẽ dần khi HTML còn đang tải (tiêu đề cột xuống 2 dòng
  khi tbody tới) và font tải xong sau sự kiện load.
  **Hạn chế đã biết**: CLS còn lại của Project Instances / Volumes (tới 0.05, default 0.024)
  nằm ngoài theme: Horizon trả bảng Django theo luồng nên trình duyệt vẽ trước khi có tbody,
  và font đổi khi tải xong (hết từ lần vào thứ hai vì woff2 đã ở cache). Theme không preload
  font trong `_stylesheets.html` (core).
  Bảng `#instances` trong iframe của Network Topology không bị ảnh hưởng: trang iframe
  (`network_topology/iframe.html`) không nạp CSS của theme. Khi nút batch xuất hiện sau thanh tìm
  kiếm, thanh tìm kiếm ngắn lại theo chiều ngang như Horizon gốc.
- **Không nháy sau lần vẽ đầu (r20)**: mọi thứ của theme có trên trang Django lúc vẽ
  lần đầu đến từ server hoặc CSS, không còn do script thêm sau đó:
  icon và mũi tên của sidebar (CSS mask chọn theo `href` của `a.openstack-panel`, map
  `$mc-icons` trong `_variables.scss`); màu + icon của nút Create / Launch / Import /
  Allocate trên toolbar bảng Django (CSS theo `.fa-plus` / id action); pill trạng thái
  (template `horizon/common/_data_table_cell.html` + filter `mycloud_status_kind`, cả
  khi Horizon làm mới hàng bằng AJAX); link "Back to list" (template
  `horizon/common/_detail_header.html`, link cuối của breadcrumb); card của trang chi
  tiết Django (template `_detail_overview.html` của từng panel và `admin/floating_ips/detail.html`,
  tiêu đề card đầu = tên panel số ít, Subnet / Port = tên network như r19); Admin › Hypervisors (meter, cột
  vCPU, cột gộp, đầu card, badge Compute Host, 2 thẻ vCPU / RAM và "N up · M down" do
  tag `mycloud_hv_*` vẽ, cùng công thức và màu với script cũ; thẻ vCPU / RAM theo tab
  đang hiện lúc tải: tab Resource Provider dùng usage Placement của các provider trong tab,
  tab khác dùng usage Nova; dung lượng "committed" = total × allocation ratio như
  `api/placement.py`, không trừ reserved — r20 không đổi công thức; tag không tự gọi
  API: khi Horizon trả riêng một tab qua AJAX (không qua `index.html`), meter của tab
  Hypervisor hiện theo tổng vật lý, màu trung tính. Ngoại lệ: khi Horizon tự mở lại
  tab đã nhớ của trình duyệt (sticky tab, URL không có `?tab=`, `horizon.tabs.js:85`), thẻ
  vCPU / RAM do JS vẽ lại sau lần vẽ đầu vì server không biết tab đó; link có `?tab=` thì
  server vẽ đúng ngay); ô mật khẩu ở trang login
  chừa sẵn chỗ nút mắt (padding 44px), nút mắt vẫn do script thêm và hiện dần theo
  `--mc-motion-enter`; thanh magic-search gốc của Octavia ẩn ngay theo
  `hz-resource-table[resource-type-name^="OS::Octavia::"]`.
  Còn do script, có chủ đích: `title` (tooltip tên đầy đủ) của ô tên bị "…" — thuộc tính,
  không đổi hình; class `mc-dashboard-static` mà accordion sidebar dùng — không đổi hình;
  nút mắt login. Bảng / toolbar Angular (Images, Key Pairs, Load Balancers, ...) do
  Angular dựng sau lần vẽ đầu (Horizon gốc cũng vậy), icon của theme gắn cùng lúc đó.
- **Gutter thanh cuộn (r20, `html { scrollbar-gutter: stable }`)**: chỗ của thanh cuộn
  trang luôn được giữ, nên card / bảng không hẹp đi 15px giữa chừng khi trang đang tải dài
  ra (Instances 1366: trước 1049 → 1034px, nay 1034px suốt). Đánh đổi, đo trên lab:
  - trang ngắn (không cuộn) cũng chừa 15px bên phải: card chi tiết ở 1440px 1123 → 1108px,
    bảng Identity Projects / Application Credentials 1121 → 1106px;
  - phần tử `position: fixed` rộng theo khung trừ gutter: `div.modal` 1440 → 1425px, nên
    dialog wizard Launch Instance (canh giữa) lệch trái 7px;
  - bảng Angular **rỗng** ở 1200–1279px: card hẹp hơn 15px làm bảng Clusters rỗng rộng hơn
    card 25px; ở khoảng này tiêu đề cột của bảng Angular rỗng được xuống dòng (R20-09),
    bảng vừa card (866 / 868px). Bảng có dữ liệu không đổi.
  Modal Bootstrap 3 (modal Django) đo thanh cuộn khi mở rồi đệm `padding-right` bằng bề
  rộng thanh cuộn cho `body`, `.navbar-fixed-top` / `.navbar-fixed-bottom` và (khi dialog
  cao hơn khung) `padding-left/right` cho `.modal`, bằng style inline. UI Bootstrap (modal
  Angular) cũng có nhánh đệm `padding-right` cho `body` khi trang đang có thanh cuộn. Khi
  gutter được giữ thì không còn khoảng trống nào để bù, nên phần đệm này làm trang phía
  sau modal hẹp đi 15px. Theme chặn bằng CSS trong `@supports (scrollbar-gutter: stable)`:
  `padding-right: 0 !important` cho `body.modal-open` và hai thanh cố định, `padding-left/
  right: 0 !important` cho `body.modal-open .modal` (3 `!important`, cần để thắng style
  inline). Body và thanh trên của theme không có `padding-right` riêng (padding của thanh
  trên nằm ở `.container-fluid`). Trình duyệt không hỗ trợ `scrollbar-gutter` giữ nguyên
  phần đệm của Bootstrap. Không sửa JS của Bootstrap / UI Bootstrap.
- **Clusters (Magnum) ở ≤520px** (R21-05): `.row` của `clusterStatsController` (margin
  −15px của Bootstrap trong khung nội dung 12px trên điện thoại) từng làm trang cuộn ngang
  3px; theme bỏ margin âm của hàng đó, chọn theo `hz-resource-panel[resource-type-name=
  "OS::Magnum::Cluster"]` + controller (phụ thuộc template của plugin), đo lại 390px:
  không cuộn ngang.
- **Giữ như Horizon (chuyển động)**: modal Django không có transition (Horizon không dùng
  `.fade` cho modal Django); wizard Angular giữ `.modal.fade` của Bootstrap (0.15s, dialog
  0.3s); long task 100–300 ms khi tải trang và khoảng 500 ms khi mở Launch Instance là
  của Horizon / Angular (theme default đo y hệt); hàng "no rows" của bảng Angular biến mất
  khi có dữ liệu (default cũng có).
- **Cổng CSS của theme default / material (từ r18)**: `static/dashboard/scss/components/_icons.scss`
  (dòng do theme thêm, `@keyframes fa-spin`) kết thúc ở `rotate(360deg)` thay vì 359deg,
  nên CSS nén của default / material đổi đúng 1 dòng so với r17. Mốc mới để so "default /
  material không đổi": default `5eb3e7e1ee27`, material `29e8fe8dc881` (md5 12 ký tự đầu
  của file CSS nén, `compress --force`, Horizon 2026.1).
- **Badge trạng thái** chỉ chuyển màu khi class đổi trên cùng một node; hàng được làm mới
  bằng AJAX (`replaceWith`) hiện màu mới ngay, không có chuyển tiếp.
- **Đã xét, giữ như Horizon** (audit skill design r17, mục 1 và 5): đơn vị dính số
  ("497GB", đúng kiểu filter `sizeformat` của Horizon); phần trăm "38%" không qua
  `Intl` (Horizon in cùng kiểu); `pointer-events: none` trên `.btn.disabled` (Bootstrap 3
  y hệt); skeleton của bảng Angular animate `background-position` (đã tắt khi
  reduced-motion); cột Flavor / AZ không ellipsis (`nowrap`, quét 224 phép đo không
  tràn). Toolbar và drawer: xem mục reduced-motion ở trên (đã sửa ở r19).
