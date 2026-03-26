<template>
  <div id="app">
    <!-- 地图底层 -->
    <div id="map-container"></div>

    <!-- GPS 定位点 -->
    <div
      class="location-marker gps-marker"
      v-if="showGpsMarker"
      :style="{ left: gpsMarkerX + 'px', top: gpsMarkerY + 'px' }"
      @mouseenter="showGpsTooltip = true"
      @mouseleave="showGpsTooltip = false"
    >
      <img src="@/assets/GPSLocation.png" alt="GPS定位" />
      <div class="location-tooltip gps-tooltip" v-if="showGpsTooltip">
        <div class="tooltip-content">
          <span class="tooltip-label">GPS定位：</span>
          <span class="tooltip-value">{{ gpsLng.toFixed(6) }}, {{ gpsLat.toFixed(6) }}</span>
        </div>
      </div>
    </div>

    <!-- 当前选中经纬度定位点 -->
    <div
      class="location-marker tip-marker"
      v-if="showTipMarker"
      :style="{ left: tipMarkerX + 'px', top: tipMarkerY + 'px' }"
      @mouseenter="showTipTooltip = true"
      @mouseleave="showTipTooltip = false"
    >
      <img src="@/assets/TipLocation.png" alt="当前定位" />
      <div class="location-tooltip tip-tooltip" v-if="showTipTooltip">
        <div class="tooltip-content">
          <span class="tooltip-label">当前点：</span>
          <span class="tooltip-value">{{ lng }}, {{ lat }}</span>
        </div>
      </div>
    </div>

    <!-- 顶部栏 -->
    <div class="top-bar">
      <img class="top-bar-bg" src="@/assets/TOP_back.png" alt="顶部栏背景" />
      <div class="top-bar-center-text">QGC MORE</div>

      <div class="top-bar-left-data">
        <div class="data-row row-1">
          <div class="data-item">
            <span class="data-name">FPS：</span>
            <span class="data-value1">{{ fps }}</span>
          </div>
          <div class="data-item">
            <span class="data-name">CPU：</span>
            <span class="data-value1">{{ cpuUsage }}</span>
          </div>
          <div class="data-item">
            <span class="data-name">经度：</span>
            <span class="data-value2">{{ lng }}</span>
          </div>
          <div class="data-item">
            <span class="data-name">纬度：</span>
            <span class="data-value2">{{ lat }}</span>
          </div>
        </div>
        <div class="data-row row-2">
          <div class="data-item">
            <span class="data-name">当前连接载具数：</span>
            <span class="data-value1">{{ vehicle_num }}</span>
          </div>
        </div>
      </div>

      <div class="top-bar-right-data">
        <div class="temp-hum-box">
          <div class="current-temp">{{ temperature }} ℃</div>
          <div class="current-humidity">{{ humidity }} %</div>
        </div>

        <div class="weather-icon-box">
          <img
            v-if="mappedWeatherIcon"
            :src="getWeatherIconPath(mappedWeatherIcon)"
            :alt="`${weatherIcon}天气图标`"
            class="weather-icon"
            @error="handleIconError"
          />
        </div>

        <div class="date-box">
          <div class="current-date">{{ currentDate }}</div>
          <div class="current-week">{{ currentWeek }}</div>
        </div>

        <div class="time-box">
          <span class="current-time">{{ currentTime }}</span>
        </div>
      </div>
    </div>

    <!-- 地图控件 -->
    <div class="map-controls">
      <div class="map-btn icon-btn" @click="locate">
        <img src="@/assets/map-icons/Locate.png" />
      </div>
      <div class="map-btn icon-btn" @click="switchLayer">
        <img src="@/assets/map-icons/exPic.png" />
      </div>
      <div class="map-btn icon-btn" @click="toggleRoadNet">
        <img :src="roadNetOn ? roadNetOnImg : roadNetOffImg" />
      </div>
      <div class="map-btn icon-btn" @click="LONLATlocate">
        <img src="@/assets/map-icons/LONLATLocate.png" />
      </div>
      <!-- 新增：地名定位按钮 -->
      <div class="map-btn icon-btn" @click="wordLocate">
        <img src="@/assets/map-icons/WordLocate.png" />
      </div>
      <button class="map-btn text-btn" @click="toggleNoFlyVisibility">
        {{ noFlyVisible ? '隐藏禁飞区' : '显示禁飞区' }}
      </button>
      <button v-if="!isNoFlyDrawing" class="map-btn text-btn" @click="startNoFlyDrawing">
        新增禁飞区
      </button>
      <button v-else class="map-btn text-btn text-btn-primary" @click="finishNoFlyDrawing">
        完成绘制
      </button>
      <button v-if="isNoFlyDrawing" class="map-btn text-btn" @click="cancelNoFlyDrawing">
        取消绘制
      </button>
      <div class="nofly-status">
        <div>禁飞区: {{ noFlyZoneCount }} 个</div>
        <div v-if="isNoFlyDrawing">绘制中: {{ draftNoFlyPath.length }} 点</div>
      </div>
      <button class="map-btn text-btn" @click="toggleNoFlyManager">
        {{ isNoFlyManagerCollapsed ? '禁飞区管理' : '关闭禁飞区管理' }}
      </button>
      <div class="nofly-manager" v-if="!isNoFlyManagerCollapsed">
        <div class="nofly-manager-title">禁飞区管理（可滚动）</div>
        <div class="nofly-list">
          <div class="nofly-empty" v-if="noFlyZoneCount === 0">暂无禁飞区</div>
          <div class="nofly-item" v-for="(zone, idx) in noFlyZones" :key="`zone-${idx}`">
            <div class="nofly-item-name">禁飞区 {{ idx + 1 }} ({{ zone.length }} 点)</div>
            <div class="nofly-item-actions">
              <button class="nofly-mini-btn" @click="focusNoFlyZone(idx)">定位</button>
              <button class="nofly-mini-btn danger" @click="removeNoFlyZone(idx)">删除</button>
            </div>
          </div>
        </div>
        <button class="nofly-clear-btn" :disabled="noFlyZoneCount === 0" @click="clearAllNoFlyZones">清空全部禁飞区</button>
      </div>
    </div>

    <!-- 比例尺 -->
    <div class="scale-group">
      <div class="scale-text">{{ scaleText }}</div>
      <div class="scale-line"></div>
      <div class="scale-dec-line1"></div>
      <div class="scale-dec-line2"></div>
      <div class="zoom-btns">
        <div class="zoom-btn1" @click="zoomIn"><img src="@/assets/map-icons/ScaleUp.png" /></div>
        <div class="zoom-btn2" @click="zoomOut"><img src="@/assets/map-icons/ScaleDown.png" /></div>
      </div>
    </div>

    <!-- 中间板块占位 -->
    <div class="initial-panel"></div>

    <!-- 经纬度定位弹窗 -->
    <div class="lonlat-modal" v-if="showLonlatModal">
      <div class="lonlat-modal-content">
        <p>经纬度定位</p>
        <div class="input-group">
          <label>&nbsp;&nbsp;经度：</label>
          <input
            type="number"
            v-model="inputLng"
            placeholder="请输入经度"
            step="0.000001"
            style="padding: 10px 12px 7px 10px;"
          />
        </div>
        <div class="input-group">
          <label>&nbsp;&nbsp;纬度：</label>
          <input
            type="number"
            v-model="inputLat"
            placeholder="请输入纬度"
            step="0.000001"
            style="padding: 10px 12px 7px 10px;"
          />
        </div>
        <div class="btn-group">
          <button class="cancel-btn" @click="closeLonlatModal">取消</button>
          <button class="confirm-btn" @click="confirmLonlatLocation">确定</button>
        </div>
      </div>
    </div>

    <!-- 地区查询定位弹窗 -->
    <div class="lonlat-modal" v-if="showWordModal">
      <div class="lonlat-modal-content">
        <p>地区查询</p>
        <div class="input-group">
          <label>&nbsp;&nbsp;地名：</label>
          <input
            type="text"
            v-model="inputWord"
            placeholder=" "
            @input="searchPlaces"
          />
        </div>
        <!-- 下拉选项列表 -->
        <div class="place-list" v-if="placeList.length > 0">
          <div 
            class="place-item" 
            v-for="(item, index) in placeList" 
            :key="index"
            @click="selectPlace(item)"
          >
            {{ item.name }}<span v-if="item.city"> ({{ item.city }})</span>
          </div>
        </div>
        <div class="btn-group">
          <button class="cancel-btn" @click="closeWordModal">取消</button>
          <button class="confirm-btn" @click="confirmWordLocation">确定</button>
        </div>
      </div>
    </div>

    <!-- 底部栏背景 -->
    <div class="bottom-bar">
      <img class="bottom-bar-bg" src="@/assets/BOTTOM_back.png" alt="底部栏背景" />
    </div>

    <!-- 底部自然语言路径规划输入框 -->
    <div class="nlp-panel" :class="{ collapsed: isNlpCollapsed }">
      <div class="nlp-panel-header" @click="toggleNlpPanel">
        <span>自然语言航线指令</span>
        <span class="collapse-icon">{{ isNlpCollapsed ? '展开' : '收起' }}</span>
      </div>
      <div class="nlp-panel-body" v-if="!isNlpCollapsed">
        <textarea
          v-model="nlCommand"
          class="nlp-textarea"
          placeholder="请输入无人机航线规划指令，例如：从当前位置起飞，巡检A/B/C三点后返航。"
        ></textarea>
        <div class="nlp-status" v-if="nlpStatusText">{{ nlpStatusText }}</div>
        <div class="poi-picker" v-if="showPoiPicker">
          <div class="poi-picker-title">{{ poiPickerTitle }}</div>
          <div
            class="poi-item"
            v-for="(item, idx) in poiCandidates"
            :key="`${item.lng}-${item.lat}-${idx}`"
            @click="selectPoiCandidate(item)"
          >
            <div class="poi-index">候选 {{ idx + 1 }}</div>
            <div class="poi-name">{{ item.name }}</div>
            <div class="poi-meta">{{ item.address || '无详细地址' }}</div>
            <div class="poi-meta">{{ item.lng.toFixed(6) }}, {{ item.lat.toFixed(6) }}</div>
          </div>
          <div class="poi-actions">
            <button class="poi-cancel-btn" @click="cancelPoiPicker">取消本次解析</button>
          </div>
        </div>
        <div class="nlp-panel-actions">
          <button class="nlp-submit-btn" @click="submitNlpCommand" :disabled="isNlpParsing">
            {{ isNlpParsing ? '解析中...' : '提取任务并规划' }}
          </button>
          <button class="nlp-export-btn" @click="exportPlannedWaypoints" :disabled="!hasPlannedMissions">
            导出QGC航点
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, computed, watch } from 'vue'
import AMapLoader from '@amap/amap-jsapi-loader'
import axios from 'axios';
import roadNetOffImg from '@/assets/map-icons/LoadWebOff.png'
import roadNetOnImg from '@/assets/map-icons/LoadWebOn.png'

let map = null
let layerNormal = null
let layerSat = null
let layerRoadNet = null
let AMapRef = null
let startPointMarker = null
let endPointMarker = null

const DEFAULT_APP_ID = 'bf6a49c7'
const DEFAULT_API_KEY = '2418f39996697854c4564cd54421c66a'
const DEFAULT_API_SECRET = 'ZjVjOGY0NzNkOTE1YThhMjg3MzhhMTI1'
const SPARK_WS_HOST = 'spark-api.xf-yun.com'
const SPARK_WS_PATH = '/v4.0/chat'
const SPARK_WS_URL = `wss://${SPARK_WS_HOST}${SPARK_WS_PATH}`

const roadNetOn = ref(false)
const isSatellite = ref(true)
const isNlpCollapsed = ref(false)
const nlCommand = ref('')
const isNlpParsing = ref(false)
const nlpStatusText = ref('')
const noFlyVisible = ref(true)
const isNoFlyDrawing = ref(false)
const isNoFlyManagerCollapsed = ref(true)
const noFlyZones = ref([])
const draftNoFlyPath = ref([])
const showPoiPicker = ref(false)
const poiPickerTitle = ref('')
const poiCandidates = ref([])
const pendingSelectionContext = ref(null)
const pendingMissions = ref([])
const poiCityHint = ref('')
const userGeoPoint = ref(null)
const noFlyZoneCount = computed(() => noFlyZones.value.length)
const NO_FLY_STORAGE_KEY = 'qgc_more_no_fly_zones_v1'
const plannedMissions = ref([])
const hasPlannedMissions = computed(() => plannedMissions.value.length > 0)
const DEFAULT_ROUTE_ALT_M = 40.0

let noFlyPolygonOverlays = []
let draftNoFlyPolyline = null
let draftNoFlyPolygon = null
let plannedRoutePolylines = []
let missionPointMarkers = []
let conflictHintOverlays = []

const lng = ref('113.043409')
const lat = ref('28.259933')
const scaleText = ref('200米')
const fps = ref(0)
const cpuUsage = ref('0%')
const vehicle_num = ref(0)

const currentTime = ref('')
const currentDate = ref('')
const currentWeek = ref('')
const temperature = ref('--')
const humidity = ref('--')
const weatherIcon = ref('')

const gpsLng = ref(0)
const gpsLat = ref(0)
const showGpsMarker = ref(false)
const gpsMarkerX = ref(0)
const gpsMarkerY = ref(0)
const showGpsTooltip = ref(false)

const showTipMarker = ref(true)
const tipMarkerX = ref(0)
const tipMarkerY = ref(0)
const showTipTooltip = ref(false)

const mappedWeatherIcon = computed(() => {
  if(!weatherIcon.value || weatherIcon.value === "--") return '';
  return weatherIconMap[weatherIcon.value.trim()] || '';
});

const getWeatherIconPath = (iconName) => {
  try {
    return require(`@/assets/weather-icons/${iconName}.png`);
  } catch (e) {
    console.warn(`天气图标 ${iconName}.png 不存在`);
    return require(`@/assets/weather-icons/未知.png`);
  }
};

const handleIconError = (e) => {
  try {
    e.target.src = require(`@/assets/weather-icons/未知.png`);
    e.target.onerror = null;
  } catch (err) {
    console.error('默认天气图标加载失败', err);
  }
};

const toggleNlpPanel = () => {
  isNlpCollapsed.value = !isNlpCollapsed.value
}

const submitNlpCommand = async () => {
  const command = nlCommand.value.trim()
  if (!command) {
    alert('请输入航线规划指令')
    return
  }

  isNlpParsing.value = true
  showPoiPicker.value = false
  poiCandidates.value = []
  pendingSelectionContext.value = null
  pendingMissions.value = []
  nlpStatusText.value = '正在调用大模型解析任务...'

  try {
    const missions = await extractFlightMissionsBySpark(command)
    pendingMissions.value = missions.map((m) => ({ ...m, overrides: {} }))
    await continuePlanFromPendingMissions()
  } catch (error) {
    if (error?.code === 'POI_CHOICE_REQUIRED') {
      showPoiPicker.value = true
      poiCandidates.value = error.candidates || []
      const pointKey = error.pointName === '起点' ? 'start' : 'end'
      pendingSelectionContext.value = {
        missionIndex: error.missionIndex,
        pointKey
      }
      poiPickerTitle.value = `${error.droneId} 的${error.pointName}“${error.placeName}”匹配到多个地点，请选择一个：`
      nlpStatusText.value = `待确认 ${error.droneId} 的${error.pointName}候选地点`
      return
    }
    console.error('星火提取失败:', error)
    nlpStatusText.value = `提取失败：${error.message || '请检查模型参数或网络'}`
    alert(`提取失败：${error.message || '请检查模型参数或网络'}`)
    pendingMissions.value = []
    pendingSelectionContext.value = null
  } finally {
    isNlpParsing.value = false
  }
}

function normalizePoint(point, pointName) {
  if (!point || typeof point !== 'object') {
    throw new Error(`${pointName}缺失`)
  }
  const lngNum = Number(point.lng ?? point.lon)
  const latNum = Number(point.lat)
  if (Number.isNaN(lngNum) || Number.isNaN(latNum)) {
    throw new Error(`${pointName}经纬度格式错误`)
  }
  return { lng: lngNum, lat: latNum }
}

function resolvePointByPlaceName(placeName, pointName) {
  if (!AMapRef) {
    return Promise.reject(new Error('高德地图尚未初始化'))
  }

  const keyword = String(placeName || '').trim()
  if (!keyword) {
    return Promise.reject(new Error(`${pointName}地名为空`))
  }

  return new Promise((resolve, reject) => {
    const placeSearch = new AMapRef.PlaceSearch({
      pageSize: 1,
      pageIndex: 1,
      city: '全国',
      citylimit: false,
      map: null
    })

    placeSearch.search(keyword, (status, result) => {
      if (status !== 'complete' || !result?.poiList?.pois?.length) {
        reject(new Error(`${pointName}地名未查到：${keyword}`))
        return
      }

      const first = result.poiList.pois[0]
      if (!first?.location) {
        reject(new Error(`${pointName}地名缺少坐标：${keyword}`))
        return
      }

      resolve({
        lng: Number(first.location.lng),
        lat: Number(first.location.lat)
      })
    })
  })
}

function searchPoiCandidatesByName(placeName) {
  if (!AMapRef) {
    return Promise.reject(new Error('高德地图尚未初始化'))
  }

  const keyword = String(placeName || '').trim()
  if (!keyword) {
    return Promise.resolve([])
  }

  const cleanKeyword = normalizePlaceKeyword(keyword)
  const keywords = buildPoiSearchKeywords(cleanKeyword)
  const shouldPreferLocal = !hasExplicitRegionInfo(cleanKeyword) && !!poiCityHint.value

  return new Promise((resolve) => {
    const runSearch = (key, city = '全国', citylimit = false) => new Promise((res) => {
      const placeSearch = new AMapRef.PlaceSearch({
        pageSize: 10,
        pageIndex: 1,
        city,
        citylimit,
        map: null
      })

      placeSearch.search(key, (status, result) => {
        if (status !== 'complete' || !result?.poiList?.pois?.length) {
          res([])
          return
        }

        const list = result.poiList.pois
          .filter((item) => item?.location)
          .map((item) => ({
            name: item.name || key,
            city: item.cityname || '',
            address: `${item.cityname || ''}${item.adname || ''}${item.address || ''}`,
            lng: Number(item.location.lng),
            lat: Number(item.location.lat)
          }))

        res(list)
      })
    })

    const dedupeCandidates = (items) => {
      const map = new Map()
      items.forEach((item) => {
        const key = `${normalizePoiText(item.name)}_${Number(item.lng).toFixed(6)}_${Number(item.lat).toFixed(6)}`
        if (!map.has(key)) map.set(key, item)
      })
      return Array.from(map.values())
    }

    ;(async () => {
      const merged = []
      if (shouldPreferLocal) {
        for (const key of keywords) {
          const localList = await runSearch(key, poiCityHint.value, true)
          if (localList.length) merged.push(...localList)
        }
      }

      for (const key of keywords) {
        const list = await runSearch(key)
        if (list.length) merged.push(...list)
      }

      const deduped = dedupeCandidates(merged)
      resolve(sortPoiCandidates(deduped, cleanKeyword))
    })()
  })
}

function normalizeCityName(cityName) {
  const text = String(cityName || '').trim()
  if (!text) return ''
  return text.replace(/市$/g, '')
}

function calcDistanceMeters(aLng, aLat, bLng, bLat) {
  const toRad = (v) => v * Math.PI / 180
  const dLat = toRad(bLat - aLat)
  const dLng = toRad(bLng - aLng)
  const lat1 = toRad(aLat)
  const lat2 = toRad(bLat)
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2
  return 2 * 6371000 * Math.asin(Math.min(1, Math.sqrt(h)))
}

function scorePoiCandidate(item, keyword) {
  let score = 0
  const targetCity = normalizeCityName(poiCityHint.value)
  const cityText = normalizeCityName(item.city || item.address || '')
  const key = normalizePoiText(keyword)
  const nameNorm = normalizePoiText(item.name)

  if (nameNorm === key) {
    score += 400000
  } else if (nameNorm.includes(key)) {
    score += 180000
  } else {
    // 对“岳麓山/香麓山”这类近似名进行弱惩罚，避免误排在前。
    const overlap = key && nameNorm
      ? Array.from(new Set(key.split(''))).filter((ch) => nameNorm.includes(ch)).length
      : 0
    score += overlap * 600
    if (key && key.length >= 2 && overlap <= 1) score -= 30000
  }

  if (targetCity && cityText.includes(targetCity)) {
    score += 35000
  }

  if (userGeoPoint.value && Number.isFinite(item.lng) && Number.isFinite(item.lat)) {
    const dist = calcDistanceMeters(userGeoPoint.value.lng, userGeoPoint.value.lat, item.lng, item.lat)
    score -= dist * 0.05
  }

  return score
}

function normalizePoiText(text) {
  return String(text || '')
    .trim()
    .replace(/[\s·•，,。；;：:、\-()（）\[\]【】]/g, '')
    .replace(/(地铁站|公交站|风景区|景区|公园|旅游区|度假区)$/g, '')
}

function sortPoiCandidates(list, keyword) {
  if (!Array.isArray(list) || !list.length) return []
  return list
    .map((item) => ({ ...item, _score: scorePoiCandidate(item, keyword) }))
    .sort((a, b) => b._score - a._score)
    .map(({ _score, ...item }) => item)
}

function detectUserGeoForPoiBias() {
  if (!navigator?.geolocation) return
  navigator.geolocation.getCurrentPosition((pos) => {
    const lngNum = Number(pos?.coords?.longitude)
    const latNum = Number(pos?.coords?.latitude)
    if (!Number.isFinite(lngNum) || !Number.isFinite(latNum)) return
    userGeoPoint.value = { lng: lngNum, lat: latNum }
    refreshPoiCityHintByLocation(lngNum, latNum)
  })
}

function detectCityByIpForPoiBias() {
  if (!AMapRef?.CitySearch) return
  const citySearch = new AMapRef.CitySearch()
  citySearch.getLocalCity((status, result) => {
    if (status !== 'complete') return
    const city = String(result?.city || result?.province || '').trim()
    if (city && !poiCityHint.value) {
      poiCityHint.value = city
    }
  })
}

function initPoiLocationBias() {
  detectUserGeoForPoiBias()
  detectCityByIpForPoiBias()
}

function normalizePlaceKeyword(raw) {
  return String(raw || '')
    .trim()
    .replace(/^[\s"'“”‘’]+|[\s"'“”‘’]+$/g, '')
    .replace(/[。；;，,、.!！？?]+$/g, '')
    .replace(/^(从|到)+/g, '')
    .trim()
}

function buildPoiSearchKeywords(keyword) {
  const list = []
  const push = (value) => {
    const v = normalizePlaceKeyword(value)
    if (!v) return
    if (!list.includes(v)) list.push(v)
  }

  push(keyword)
  push(keyword.replace(/大学校区$/, '大学'))
  push(keyword.replace(/校区$/, ''))
  if (!keyword.includes('长沙')) {
    push(`长沙${keyword}`)
    push(`${keyword}长沙`)
  }
  return list
}

function hasExplicitRegionInfo(keyword) {
  const text = String(keyword || '')
  if (!text) return false
  if (/(省|市|自治区|特别行政区|自治州|地区|盟)/.test(text)) return true

  const regionNames = [
    '北京', '上海', '天津', '重庆',
    '河北', '山西', '辽宁', '吉林', '黑龙江',
    '江苏', '浙江', '安徽', '福建', '江西', '山东',
    '河南', '湖北', '湖南', '广东', '海南',
    '四川', '贵州', '云南', '陕西', '甘肃', '青海',
    '台湾', '内蒙古', '广西', '西藏', '宁夏', '新疆',
    '香港', '澳门'
  ]

  return regionNames.some((name) => text.includes(name))
}

async function refreshPoiCityHintByLocation(lngNum, latNum) {
  const lngVal = Number(lngNum)
  const latVal = Number(latNum)
  if (Number.isNaN(lngVal) || Number.isNaN(latVal)) return

  try {
    const res = await axios.get('https://restapi.amap.com/v3/geocode/regeo', {
      params: {
        key: '1ab16ad22702b1db49dec471a4e87f3f9',
        location: `${lngVal},${latVal}`,
        output: 'JSON'
      }
    })
    const component = res?.data?.regeocode?.addressComponent
    const cityRaw = Array.isArray(component?.city) ? component.city[0] : component?.city
    const city = String(cityRaw || component?.province || '').trim()
    if (city) poiCityHint.value = city
  } catch (error) {
    // ignore city hint failures to avoid blocking planning flow
  }
}

async function resolvePointFromModel(rawPoint, pointName) {
  if (rawPoint && typeof rawPoint === 'object') {
    return normalizePoint(rawPoint, pointName)
  }
  if (typeof rawPoint === 'string') {
    const candidates = await searchPoiCandidatesByName(rawPoint)
    if (!candidates.length) {
      throw new Error(`${pointName}地名未查到：${rawPoint}`)
    }
    if (candidates.length === 1) {
      return { lng: candidates[0].lng, lat: candidates[0].lat }
    }

    const choiceError = new Error('需要选择候选地点')
    choiceError.code = 'POI_CHOICE_REQUIRED'
    choiceError.pointName = pointName
    choiceError.placeName = rawPoint
    choiceError.candidates = candidates.slice(0, 3)
    throw choiceError
  }
  throw new Error(`${pointName}格式错误`)
}

async function resolveMissionToPoints(mission, missionIndex) {
  const start = await resolvePointFromModel(mission.overrides.start || mission.start, '起点')
  const end = await resolvePointFromModel(mission.overrides.end || mission.end, '终点')
  return {
    missionIndex,
    droneId: mission.droneId,
    start,
    end,
    startName: deriveMissionPointLabel(mission.start, mission.overrides.start, start, '起点'),
    endName: deriveMissionPointLabel(mission.end, mission.overrides.end, end, '终点')
  }
}

async function resolvePendingMissionsToPoints() {
  const resolved = []
  for (let i = 0; i < pendingMissions.value.length; i += 1) {
    const mission = pendingMissions.value[i]
    try {
      const missionPoints = await resolveMissionToPoints(mission, i)
      resolved.push(missionPoints)
    } catch (error) {
      if (error?.code === 'POI_CHOICE_REQUIRED') {
        error.missionIndex = i
        error.droneId = mission.droneId
      }
      throw error
    }
  }
  return resolved
}

function summarizeMissionResult(missions) {
  const missionCount = missions.length
  const totalWaypoints = missions.reduce((sum, item) => sum + item.route.length, 0)
  return `提取成功并完成 ${missionCount} 架无人机避障规划（A*可见图+栅格兜底，规避全部禁飞区）：总计 ${totalWaypoints} 个航点，可导出QGC航点文件。`
}

async function continuePlanFromPendingMissions() {
  clearConflictHintOverlays()
  const resolved = await resolvePendingMissionsToPoints()
  const missions = resolved.map((item) => {
    try {
      const route = planRouteAvoidNoFlySafe(item.start, item.end, noFlyZones.value)
      return {
        droneId: item.droneId,
        start: item.start,
        end: item.end,
        startName: item.startName,
        endName: item.endName,
        route
      }
    } catch (error) {
      const reason = String(error?.message || '路径规划失败')
      const conflict = findMissionNoFlyConflict(item.start, item.end, noFlyZones.value)
      if (conflict) {
        const detail = {
          ...conflict,
          droneId: item.droneId,
          start: item.start,
          end: item.end,
          startName: item.startName,
          endName: item.endName
        }
        showMissionConflictHint(detail)
        throw new Error(buildMissionConflictText(detail))
      }
      if (reason.includes('起点位于禁飞区内')) {
        throw new Error(`${item.droneId} 的起点位于禁飞区内，无法规划`)
      }
      if (reason.includes('终点位于禁飞区内')) {
        throw new Error(`${item.droneId} 的终点位于禁飞区内，无法规划`)
      }
      throw new Error(`${item.droneId} 规划失败：${reason}`)
    }
  })

  plannedMissions.value = missions
  drawPlannedMissions(missions)
  nlpStatusText.value = summarizeMissionResult(missions)

  pendingMissions.value = []
  pendingSelectionContext.value = null
  showPoiPicker.value = false
  poiCandidates.value = []
}

async function selectPoiCandidate(item) {
  const ctx = pendingSelectionContext.value
  if (!ctx) return
  const mission = pendingMissions.value[ctx.missionIndex]
  if (!mission) return

  mission.overrides[ctx.pointKey] = {
    lng: item.lng,
    lat: item.lat,
    name: item.name,
    address: item.address
  }

  showPoiPicker.value = false
  poiCandidates.value = []
  pendingSelectionContext.value = null
  nlpStatusText.value = '已选择候选地点，继续解析中...'

  try {
    await continuePlanFromPendingMissions()
  } catch (error) {
    if (error?.code === 'POI_CHOICE_REQUIRED') {
      showPoiPicker.value = true
      poiCandidates.value = error.candidates || []
      const pointKey = error.pointName === '起点' ? 'start' : 'end'
      pendingSelectionContext.value = {
        missionIndex: error.missionIndex,
        pointKey
      }
      poiPickerTitle.value = `${error.droneId} 的${error.pointName}“${error.placeName}”匹配到多个地点，请选择一个：`
      nlpStatusText.value = `待确认 ${error.droneId} 的${error.pointName}候选地点`
      return
    }
    console.error('候选地点确认后解析失败:', error)
    nlpStatusText.value = `提取失败：${error.message || '请重试'}`
    alert(`提取失败：${error.message || '请重试'}`)
    pendingMissions.value = []
    pendingSelectionContext.value = null
  }
}

function cancelPoiPicker() {
  showPoiPicker.value = false
  poiCandidates.value = []
  pendingSelectionContext.value = null
  pendingMissions.value = []
  nlpStatusText.value = '已取消本次解析'
}

function extractJsonObject(text) {
  const raw = String(text || '').trim()
  if (!raw) {
    throw new Error('模型未返回内容')
  }

  const fenced = raw.match(/```(?:json)?\s*(\{[\s\S]*\})\s*```/i)
  const candidate = fenced?.[1] || raw

  try {
    const parsed = JSON.parse(candidate)
    if (parsed && typeof parsed === 'object') return parsed
  } catch (error) {
    // continue to loose parse
  }

  const start = raw.indexOf('{')
  const end = raw.lastIndexOf('}')
  if (start >= 0 && end > start) {
    const sliced = raw.slice(start, end + 1)
    return JSON.parse(sliced)
  }

  throw new Error('模型输出不是有效JSON')
}

function toBase64(bytes) {
  let binary = ''
  const chunkSize = 0x8000
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const chunk = bytes.subarray(i, i + chunkSize)
    binary += String.fromCharCode(...chunk)
  }
  return btoa(binary)
}

async function hmacSha256Base64(secret, message) {
  const enc = new TextEncoder()
  const key = await crypto.subtle.importKey(
    'raw',
    enc.encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  )
  const signature = await crypto.subtle.sign('HMAC', key, enc.encode(message))
  return toBase64(new Uint8Array(signature))
}

async function buildSparkWsUrl() {
  const date = new Date().toUTCString()
  const signatureOrigin = `host: ${SPARK_WS_HOST}\ndate: ${date}\nGET ${SPARK_WS_PATH} HTTP/1.1`
  const signature = await hmacSha256Base64(DEFAULT_API_SECRET, signatureOrigin)
  const authorizationOrigin = `api_key="${DEFAULT_API_KEY}", algorithm="hmac-sha256", headers="host date request-line", signature="${signature}"`
  const authorization = btoa(authorizationOrigin)

  const query = new URLSearchParams({
    authorization,
    date,
    host: SPARK_WS_HOST
  })

  return `${SPARK_WS_URL}?${query.toString()}`
}

async function callSparkWebSocket(messages) {
  const wsUrl = await buildSparkWsUrl()

  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl)
    const chunks = []
    const timeoutTimer = setTimeout(() => {
      try { ws.close() } catch (error) { /* noop */ }
      reject(new Error('星火调用超时，请稍后重试'))
    }, 60000)

    ws.onopen = () => {
      const payload = {
        header: {
          app_id: DEFAULT_APP_ID,
          uid: 'qgc_more_web'
        },
        parameter: {
          chat: {
            domain: '4.0Ultra',
            temperature: 0.1,
            max_tokens: 512
          }
        },
        payload: {
          message: {
            text: messages
          }
        }
      }
      ws.send(JSON.stringify(payload))
    }

    ws.onmessage = (event) => {
      try {
        const resp = JSON.parse(event.data)
        const code = Number(resp?.header?.code || 0)
        if (code !== 0) {
          clearTimeout(timeoutTimer)
          ws.close()
          reject(new Error(resp?.header?.message || `星火返回错误 code=${code}`))
          return
        }

        const choices = resp?.payload?.choices || {}
        const textList = choices?.text || []
        if (Array.isArray(textList) && textList[0]?.content) {
          chunks.push(String(textList[0].content))
        }

        const status = Number(choices?.status ?? 2)
        if (status === 2) {
          clearTimeout(timeoutTimer)
          ws.close()
          resolve(chunks.join(''))
        }
      } catch (error) {
        clearTimeout(timeoutTimer)
        ws.close()
        reject(new Error('解析星火响应失败'))
      }
    }

    ws.onerror = () => {
      clearTimeout(timeoutTimer)
      reject(new Error('星火网络连接失败，请检查密钥或网络环境'))
    }

    ws.onclose = () => {
      clearTimeout(timeoutTimer)
    }
  })
}

function clearFlightMarkers() {
  if (!map) return
  if (startPointMarker) {
    map.remove(startPointMarker)
    startPointMarker = null
  }
  if (endPointMarker) {
    map.remove(endPointMarker)
    endPointMarker = null
  }
}

function clearPlannedRouteOverlay() {
  if (!map) return
  plannedRoutePolylines.forEach((line) => map.remove(line))
  missionPointMarkers.forEach((mk) => map.remove(mk))
  plannedRoutePolylines = []
  missionPointMarkers = []
}

function clearConflictHintOverlays() {
  if (!map) return
  conflictHintOverlays.forEach((overlay) => map.remove(overlay))
  conflictHintOverlays = []
}

function defaultDroneIdByIndex(index) {
  return `UAV${index + 1}`
}

function normalizeDroneId(id, index) {
  const raw = String(id || '').trim()
  return raw || defaultDroneIdByIndex(index)
}

function formatPointLabel(point) {
  const lngNum = Number(point?.lng)
  const latNum = Number(point?.lat)
  if (Number.isFinite(lngNum) && Number.isFinite(latNum)) {
    return `${lngNum.toFixed(6)},${latNum.toFixed(6)}`
  }
  return '未知点位'
}

function deriveMissionPointLabel(rawPoint, overridePoint, resolvedPoint, pointName) {
  if (overridePoint?.name && String(overridePoint.name).trim()) {
    return String(overridePoint.name).trim()
  }
  if (typeof rawPoint === 'string' && rawPoint.trim()) {
    return rawPoint.trim()
  }
  if (rawPoint?.name && String(rawPoint.name).trim()) {
    return String(rawPoint.name).trim()
  }
  return `${pointName}(${formatPointLabel(resolvedPoint)})`
}

function sanitizeFilename(name) {
  return String(name || 'UAV').replace(/[\\/:*?"<>|\s]+/g, '_')
}

const ROUTE_COLORS = ['#00e0ff', '#67c23a', '#f56c6c', '#e6a23c', '#a272ff', '#00c2a8']

function toLocalXY(point, ref) {
  const lat0 = ref.lat * Math.PI / 180
  const x = (point.lng - ref.lng) * Math.PI / 180 * Math.cos(lat0) * 6371000
  const y = (point.lat - ref.lat) * Math.PI / 180 * 6371000
  return [x, y]
}

function toLatLng(x, y, ref) {
  const lat0 = ref.lat * Math.PI / 180
  const lat = ref.lat + (y / 6371000) * 180 / Math.PI
  const lng = ref.lng + (x / (6371000 * Math.cos(lat0))) * 180 / Math.PI
  return { lng, lat }
}

function euclid(a, b) {
  return Math.hypot(a[0] - b[0], a[1] - b[1])
}

function orient(a, b, c) {
  return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
}

function onSegment(a, b, p) {
  return p[0] >= Math.min(a[0], b[0]) - 1e-9 && p[0] <= Math.max(a[0], b[0]) + 1e-9
    && p[1] >= Math.min(a[1], b[1]) - 1e-9 && p[1] <= Math.max(a[1], b[1]) + 1e-9
}

function segmentsIntersect(a, b, c, d) {
  const o1 = orient(a, b, c)
  const o2 = orient(a, b, d)
  const o3 = orient(c, d, a)
  const o4 = orient(c, d, b)

  if ((o1 > 0) !== (o2 > 0) && (o3 > 0) !== (o4 > 0)) return true
  if (Math.abs(o1) < 1e-12 && onSegment(a, b, c)) return true
  if (Math.abs(o2) < 1e-12 && onSegment(a, b, d)) return true
  if (Math.abs(o3) < 1e-12 && onSegment(c, d, a)) return true
  if (Math.abs(o4) < 1e-12 && onSegment(c, d, b)) return true
  return false
}

function pointInPolygon(point, poly) {
  let inside = false
  for (let i = 0; i < poly.length; i++) {
    const a = poly[i]
    const b = poly[(i + 1) % poly.length]

    if (Math.abs(orient(a, b, point)) < 1e-12 && onSegment(a, b, point)) return true

    const intersect = ((a[1] > point[1]) !== (b[1] > point[1]))
      && (point[0] < (b[0] - a[0]) * (point[1] - a[1]) / ((b[1] - a[1]) + 1e-30) + a[0])
    if (intersect) inside = !inside
  }
  return inside
}

function segmentCrossesPolygon(a, b, poly) {
  if (pointInPolygon(a, poly) || pointInPolygon(b, poly)) return true
  for (let i = 0; i < poly.length; i++) {
    const c = poly[i]
    const d = poly[(i + 1) % poly.length]
    if (segmentsIntersect(a, b, c, d)) return true
  }
  return false
}

function zoneContainsLngLatPoint(zone, point) {
  if (!Array.isArray(zone) || zone.length < 3) return false
  if (!point || !Number.isFinite(point.lng) || !Number.isFinite(point.lat)) return false
  return pointInPolygon([point.lng, point.lat], zone)
}

function findMissionNoFlyConflict(start, end, zonesLngLat) {
  if (!Array.isArray(zonesLngLat) || !zonesLngLat.length) return null

  for (let i = 0; i < zonesLngLat.length; i += 1) {
    const zone = zonesLngLat[i]
    if (zoneContainsLngLatPoint(zone, start)) {
      return { zoneIndex: i, zone, conflictType: 'start_inside' }
    }
  }

  for (let i = 0; i < zonesLngLat.length; i += 1) {
    const zone = zonesLngLat[i]
    if (zoneContainsLngLatPoint(zone, end)) {
      return { zoneIndex: i, zone, conflictType: 'end_inside' }
    }
  }

  const startSeg = [start.lng, start.lat]
  const endSeg = [end.lng, end.lat]
  for (let i = 0; i < zonesLngLat.length; i += 1) {
    const zone = zonesLngLat[i]
    if (Array.isArray(zone) && zone.length >= 3 && segmentCrossesPolygon(startSeg, endSeg, zone)) {
      return { zoneIndex: i, zone, conflictType: 'segment_cross' }
    }
  }

  return null
}

function getNoFlyZoneDisplayName(zoneIndex) {
  return `禁飞区 ${zoneIndex + 1}`
}

function buildMissionConflictText(detail) {
  const zoneName = getNoFlyZoneDisplayName(detail.zoneIndex)
  const startName = detail.startName || formatPointLabel(detail.start)
  const endName = detail.endName || formatPointLabel(detail.end)

  if (detail.conflictType === 'start_inside') {
    return `${detail.droneId}：起点“${startName}”到终点“${endName}”与${zoneName}冲突（起点位于禁飞区内）`
  }
  if (detail.conflictType === 'end_inside') {
    return `${detail.droneId}：起点“${startName}”到终点“${endName}”与${zoneName}冲突（终点位于禁飞区内）`
  }
  return `${detail.droneId}：起点“${startName}”到终点“${endName}”与${zoneName}冲突（路径穿越禁飞区）`
}

function getZoneCenter(zone) {
  if (!Array.isArray(zone) || !zone.length) return null
  const sum = zone.reduce((acc, p) => {
    acc.lng += Number(p[0]) || 0
    acc.lat += Number(p[1]) || 0
    return acc
  }, { lng: 0, lat: 0 })
  return [sum.lng / zone.length, sum.lat / zone.length]
}

function showMissionConflictHint(detail) {
  if (!map || !AMapRef) return
  clearConflictHintOverlays()

  const overlays = []
  const zoneName = getNoFlyZoneDisplayName(detail.zoneIndex)
  const startName = detail.startName || formatPointLabel(detail.start)
  const endName = detail.endName || formatPointLabel(detail.end)

  if (Array.isArray(detail.zone) && detail.zone.length >= 3) {
    const focusPolygon = new AMapRef.Polygon({
      path: detail.zone,
      strokeColor: '#ff2d2d',
      strokeWeight: 4,
      fillColor: '#ff5e5e',
      fillOpacity: 0.35,
      zIndex: 95
    })
    overlays.push(focusPolygon)

    const center = getZoneCenter(detail.zone)
    if (center) {
      const zoneText = new AMapRef.Text({
        text: `冲突区域：${zoneName}`,
        position: center,
        style: {
          backgroundColor: 'rgba(186, 34, 34, 0.95)',
          border: '1px solid rgba(255, 228, 228, 0.9)',
          color: '#ffffff',
          padding: '4px 8px',
          borderRadius: '6px',
          fontSize: '12px',
          fontWeight: 'bold'
        },
        zIndex: 99
      })
      overlays.push(zoneText)
    }
  }

  const startMarker = new AMapRef.Marker({
    position: [detail.start.lng, detail.start.lat],
    label: { content: `${detail.droneId} 起点：${startName}`, direction: 'top' },
    title: `${detail.droneId} 起点`
  })
  const endMarker = new AMapRef.Marker({
    position: [detail.end.lng, detail.end.lat],
    label: { content: `${detail.droneId} 终点：${endName}`, direction: 'top' },
    title: `${detail.droneId} 终点`
  })
  const conflictLine = new AMapRef.Polyline({
    path: [
      [detail.start.lng, detail.start.lat],
      [detail.end.lng, detail.end.lat]
    ],
    strokeColor: '#ff3b3b',
    strokeWeight: 3,
    strokeStyle: 'dashed',
    strokeDasharray: [10, 6],
    zIndex: 93
  })

  overlays.push(startMarker, endMarker, conflictLine)
  conflictHintOverlays = overlays
  map.add(overlays)
  map.setFitView(overlays, false, getFitViewPadding(), 16)
}

function bboxOf(poly) {
  const xs = poly.map((p) => p[0])
  const ys = poly.map((p) => p[1])
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]
}

function segmentBBox(a, b, margin = 0) {
  return [
    Math.min(a[0], b[0]) - margin,
    Math.min(a[1], b[1]) - margin,
    Math.max(a[0], b[0]) + margin,
    Math.max(a[1], b[1]) + margin
  ]
}

function bboxOverlap(a, b) {
  return !(a[2] < b[0] || a[0] > b[2] || a[3] < b[1] || a[1] > b[3])
}

function segmentClear(a, b, polygons, polygonBBoxes = null) {
  const segBB = segmentBBox(a, b)
  for (let i = 0; i < polygons.length; i++) {
    if (polygonBBoxes && polygonBBoxes[i] && !bboxOverlap(segBB, polygonBBoxes[i])) continue
    if (segmentCrossesPolygon(a, b, polygons[i])) return false
  }
  return true
}

function pathCrossesPolygons(pathXY, polygons, polygonBBoxes = null) {
  if (!Array.isArray(pathXY) || pathXY.length < 2) return false
  for (let i = 0; i < pathXY.length - 1; i++) {
    const a = pathXY[i]
    const b = pathXY[i + 1]
    for (let j = 0; j < polygons.length; j++) {
      if (polygonBBoxes) {
        const segBB = segmentBBox(a, b)
        if (polygonBBoxes[j] && !bboxOverlap(segBB, polygonBBoxes[j])) continue
      }
      if (segmentCrossesPolygon(a, b, polygons[j])) return true
    }
  }
  return false
}

function zoneBBoxLngLat(zone) {
  const lngs = zone.map((p) => p[0])
  const lats = zone.map((p) => p[1])
  return [Math.min(...lngs), Math.min(...lats), Math.max(...lngs), Math.max(...lats)]
}

function filterNearbyNoFlyZones(start, end, zonesLngLat, marginMeters = 400) {
  if (!zonesLngLat.length) return []
  const latMid = (start.lat + end.lat) / 2
  const dLat = marginMeters / 111000
  const dLng = marginMeters / (111000 * Math.max(Math.cos(latMid * Math.PI / 180), 1e-6))
  const corridor = [
    Math.min(start.lng, end.lng) - dLng,
    Math.min(start.lat, end.lat) - dLat,
    Math.max(start.lng, end.lng) + dLng,
    Math.max(start.lat, end.lat) + dLat
  ]

  return zonesLngLat.filter((zone) => {
    if (!Array.isArray(zone) || zone.length < 3) return false
    return bboxOverlap(corridor, zoneBBoxLngLat(zone))
  })
}

function routeCrossesNoFlyZones(routeLngLat, zonesLngLat) {
  if (!routeLngLat.length || !zonesLngLat.length) return false
  const ref = routeLngLat.reduce((acc, p) => {
    acc.lng += p.lng
    acc.lat += p.lat
    return acc
  }, { lng: 0, lat: 0 })
  ref.lng /= routeLngLat.length
  ref.lat /= routeLngLat.length

  const routeXY = routeLngLat.map((p) => toLocalXY(p, ref))
  const polygons = zonesLngLat
    .filter((zone) => Array.isArray(zone) && zone.length >= 3)
    .map((zone) => zone.map((p) => toLocalXY({ lng: p[0], lat: p[1] }, ref)))
  const polygonBBoxes = polygons.map((poly) => bboxOf(poly))
  return pathCrossesPolygons(routeXY, polygons, polygonBBoxes)
}

function bufferPolygonVertices(poly, bufferM) {
  if (bufferM <= 0) return poly.slice()
  const cx = poly.reduce((s, p) => s + p[0], 0) / poly.length
  const cy = poly.reduce((s, p) => s + p[1], 0) / poly.length
  return poly.map((p) => {
    const vx = p[0] - cx
    const vy = p[1] - cy
    const n = Math.hypot(vx, vy)
    if (n < 1e-9) return [p[0], p[1]]
    return [p[0] + bufferM * vx / n, p[1] + bufferM * vy / n]
  })
}

function astarShortestPath(startIdx, goalIdx, nodes, adj) {
  const h = (i) => euclid(nodes[i], nodes[goalIdx])
  const g = new Map([[startIdx, 0]])
  const prev = new Map()
  const open = [[h(startIdx), startIdx]]

  while (open.length) {
    open.sort((a, b) => a[0] - b[0])
    const [fCur, u] = open.shift()
    const gCur = g.get(u)
    if (fCur > gCur + h(u) + 1e-12) continue
    if (u === goalIdx) break

    const edges = adj.get(u) || []
    for (const [v, w] of edges) {
      const ng = gCur + w
      if (ng < (g.get(v) ?? Number.POSITIVE_INFINITY)) {
        g.set(v, ng)
        prev.set(v, u)
        open.push([ng + h(v), v])
      }
    }
  }

  if (!g.has(goalIdx)) return []
  const path = [goalIdx]
  let cur = goalIdx
  while (cur !== startIdx) {
    cur = prev.get(cur)
    path.push(cur)
  }
  path.reverse()
  return path
}

function simplifyPathByLineOfSight(pathXY, polygons, polygonBBoxes) {
  if (pathXY.length <= 2) return pathXY

  const simplified = [pathXY[0]]
  let i = 0
  while (i < pathXY.length - 1) {
    let best = i + 1
    for (let j = pathXY.length - 1; j > i + 1; j--) {
      if (segmentClear(pathXY[i], pathXY[j], polygons, polygonBBoxes)) {
        best = j
        break
      }
    }
    simplified.push(pathXY[best])
    i = best
  }
  return simplified
}

function findVisibleFreeGridCell(originXY, seedGX, seedGY, gridW, gridH, isBlockedIdx, toXY, polygons, polygonBBoxes, maxRadius = 10) {
  const inRange = (gx, gy) => gx >= 0 && gy >= 0 && gx < gridW && gy < gridH
  const tryCell = (gx, gy) => {
    if (!inRange(gx, gy)) return null
    if (isBlockedIdx(gx, gy)) return null
    const cellXY = toXY(gx, gy)
    if (!segmentClear(originXY, cellXY, polygons, polygonBBoxes)) return null
    return [gx, gy]
  }

  const seed = tryCell(seedGX, seedGY)
  if (seed) return seed

  for (let r = 1; r <= maxRadius; r += 1) {
    const minX = seedGX - r
    const maxX = seedGX + r
    const minY = seedGY - r
    const maxY = seedGY + r

    for (let gx = minX; gx <= maxX; gx += 1) {
      const top = tryCell(gx, minY)
      if (top) return top
      const bottom = tryCell(gx, maxY)
      if (bottom) return bottom
    }
    for (let gy = minY + 1; gy <= maxY - 1; gy += 1) {
      const left = tryCell(minX, gy)
      if (left) return left
      const right = tryCell(maxX, gy)
      if (right) return right
    }
  }

  return null
}

function planRouteWithGridFallback(startXY, endXY, polygons, polygonBBoxes, options = {}) {
  const {
    margin = 120,
    baseCellSize = 15,
    targetMaxCells = 220
  } = options

  const allX = [startXY[0], endXY[0]]
  const allY = [startXY[1], endXY[1]]
  polygons.forEach((poly) => {
    poly.forEach((p) => {
      allX.push(p[0])
      allY.push(p[1])
    })
  })

  let minX = Math.min(...allX) - margin
  let maxX = Math.max(...allX) + margin
  let minY = Math.min(...allY) - margin
  let maxY = Math.max(...allY) + margin

  let cellSize = baseCellSize
  let gridW = Math.ceil((maxX - minX) / cellSize) + 1
  let gridH = Math.ceil((maxY - minY) / cellSize) + 1
  if (gridW > targetMaxCells || gridH > targetMaxCells) {
    const scale = Math.max(gridW / targetMaxCells, gridH / targetMaxCells)
    cellSize *= scale
    gridW = Math.ceil((maxX - minX) / cellSize) + 1
    gridH = Math.ceil((maxY - minY) / cellSize) + 1
  }

  const toGrid = (p) => [
    Math.max(0, Math.min(gridW - 1, Math.round((p[0] - minX) / cellSize))),
    Math.max(0, Math.min(gridH - 1, Math.round((p[1] - minY) / cellSize)))
  ]
  const toXY = (gx, gy) => [minX + gx * cellSize, minY + gy * cellSize]

  const blocked = new Uint8Array(gridW * gridH)
  const isBlockedIdx = (gx, gy) => blocked[gy * gridW + gx] === 1

  for (let gy = 0; gy < gridH; gy++) {
    for (let gx = 0; gx < gridW; gx++) {
      const p = toXY(gx, gy)
      for (let i = 0; i < polygons.length; i++) {
        if (polygonBBoxes[i] && !bboxOverlap([p[0], p[1], p[0], p[1]], polygonBBoxes[i])) continue
        if (pointInPolygon(p, polygons[i])) {
          blocked[gy * gridW + gx] = 1
          break
        }
      }
    }
  }

  const [sx, sy] = toGrid(startXY)
  const [ex, ey] = toGrid(endXY)
  if (isBlockedIdx(sx, sy)) throw new Error('起点位于禁飞区内，无法规划')
  if (isBlockedIdx(ex, ey)) throw new Error('终点位于禁飞区内，无法规划')

  const startAnchor = findVisibleFreeGridCell(
    startXY, sx, sy, gridW, gridH, isBlockedIdx, toXY, polygons, polygonBBoxes, 12
  )
  const endAnchor = findVisibleFreeGridCell(
    endXY, ex, ey, gridW, gridH, isBlockedIdx, toXY, polygons, polygonBBoxes, 12
  )
  if (!startAnchor || !endAnchor) {
    throw new Error('起终点附近缺少可见安全网格，无法规划')
  }

  const [startGX, startGY] = startAnchor
  const [endGX, endGY] = endAnchor

  const startId = startGY * gridW + startGX
  const endId = endGY * gridW + endGX

  const open = [[0, startId]]
  const g = new Map([[startId, 0]])
  const prev = new Map()

  const heuristic = (id) => {
    const x = id % gridW
    const y = Math.floor(id / gridW)
    return Math.hypot(x - endGX, y - endGY)
  }

  const neighbors = [
    [1, 0, 1], [-1, 0, 1], [0, 1, 1], [0, -1, 1],
    [1, 1, Math.SQRT2], [1, -1, Math.SQRT2], [-1, 1, Math.SQRT2], [-1, -1, Math.SQRT2]
  ]

  while (open.length) {
    open.sort((a, b) => a[0] - b[0])
    const [fCur, u] = open.shift()
    const gCur = g.get(u)
    if (fCur > gCur + heuristic(u) + 1e-12) continue
    if (u === endId) break

    const ux = u % gridW
    const uy = Math.floor(u / gridW)
    for (const [dx, dy, cost] of neighbors) {
      const vx = ux + dx
      const vy = uy + dy
      if (vx < 0 || vy < 0 || vx >= gridW || vy >= gridH) continue
      if (isBlockedIdx(vx, vy)) continue
      if (!segmentClear(toXY(ux, uy), toXY(vx, vy), polygons, polygonBBoxes)) continue
      const vid = vy * gridW + vx
      const ng = gCur + cost
      if (ng < (g.get(vid) ?? Number.POSITIVE_INFINITY)) {
        g.set(vid, ng)
        prev.set(vid, u)
        open.push([ng + heuristic(vid), vid])
      }
    }
  }

  if (!g.has(endId)) {
    throw new Error('无法找到绕开禁飞区的可行路径')
  }

  const corePathXY = []
  let cur = endId
  while (cur !== startId) {
    const x = cur % gridW
    const y = Math.floor(cur / gridW)
    corePathXY.push(toXY(x, y))
    cur = prev.get(cur)
  }
  corePathXY.push(toXY(startGX, startGY))
  corePathXY.reverse()

  const pathXY = []
  const startAnchorXY = corePathXY[0]
  if (euclid(startXY, startAnchorXY) > 1e-6) pathXY.push(startXY)
  pathXY.push(...corePathXY)
  const endAnchorXY = corePathXY[corePathXY.length - 1]
  if (euclid(endAnchorXY, endXY) > 1e-6) pathXY.push(endXY)

  return simplifyPathByLineOfSight(pathXY, polygons, polygonBBoxes)
}

function planRouteAvoidNoFly(start, end, zonesLngLat, options = {}) {
  const { useNearbyFilter = true } = options
  const candidateZones = useNearbyFilter
    ? filterNearbyNoFlyZones(start, end, zonesLngLat, 400)
    : zonesLngLat
  const activeZones = candidateZones.length ? candidateZones : zonesLngLat

  const ref = {
    lng: (start.lng + end.lng) / 2,
    lat: (start.lat + end.lat) / 2
  }
  const startXY = toLocalXY(start, ref)
  const endXY = toLocalXY(end, ref)

  const rawPolygons = activeZones
    .filter((zone) => Array.isArray(zone) && zone.length >= 3)
    .map((zone) => zone.map((p) => toLocalXY({ lng: p[0], lat: p[1] }, ref)))

  // 必须规避所有禁飞区，不依赖自然语言是否提及。
  const polygons = rawPolygons.map((poly) => bufferPolygonVertices(poly, 8))
  const polygonBBoxes = polygons.map((poly) => bboxOf(poly))

  for (const poly of polygons) {
    if (pointInPolygon(startXY, poly)) {
      throw new Error('起点位于禁飞区内，无法规划')
    }
    if (pointInPolygon(endXY, poly)) {
      throw new Error('终点位于禁飞区内，无法规划')
    }
  }

  if (!polygons.length || segmentClear(startXY, endXY, polygons, polygonBBoxes)) {
    const directRoute = [start, end]
    if (routeCrossesNoFlyZones(directRoute, zonesLngLat)) {
      if (useNearbyFilter) {
        return planRouteAvoidNoFly(start, end, zonesLngLat, { useNearbyFilter: false })
      }
      throw new Error('直线路径与禁飞区冲突，无法规划')
    }
    return directRoute
  }

  const candidateVertices = polygons.flat()
  const dedup = new Map()
  for (const p of candidateVertices) {
    const key = `${Math.round(p[0] * 1000)}_${Math.round(p[1] * 1000)}`
    if (!dedup.has(key)) dedup.set(key, p)
  }

  const nodes = [startXY, endXY, ...Array.from(dedup.values())]
  const adj = new Map()
  for (let i = 0; i < nodes.length; i++) {
    for (let j = i + 1; j < nodes.length; j++) {
      if (segmentClear(nodes[i], nodes[j], polygons, polygonBBoxes)) {
        const w = euclid(nodes[i], nodes[j])
        if (!adj.has(i)) adj.set(i, [])
        if (!adj.has(j)) adj.set(j, [])
        adj.get(i).push([j, w])
        adj.get(j).push([i, w])
      }
    }
  }

  let pathXY = []
  const pathIdx = astarShortestPath(0, 1, nodes, adj)
  if (pathIdx.length) {
    pathXY = pathIdx.map((idx) => nodes[idx])
  } else {
    // 可见图失败时使用栅格A*兜底，提升复杂场景成功率。
    pathXY = planRouteWithGridFallback(startXY, endXY, polygons, polygonBBoxes)
  }

  const smoothXY = simplifyPathByLineOfSight(pathXY, polygons, polygonBBoxes)
  const finalXY = pathCrossesPolygons(smoothXY, polygons, polygonBBoxes) ? pathXY : smoothXY
  const route = finalXY.map((p) => toLatLng(p[0], p[1], ref))

  if (routeCrossesNoFlyZones(route, zonesLngLat)) {
    if (useNearbyFilter) {
      return planRouteAvoidNoFly(start, end, zonesLngLat, { useNearbyFilter: false })
    }
    throw new Error('规划结果仍与禁飞区冲突，无法生成安全航线')
  }

  return route
}

function planRouteWithRobustGridOnly(start, end, zonesLngLat) {
  const ref = {
    lng: (start.lng + end.lng) / 2,
    lat: (start.lat + end.lat) / 2
  }
  const startXY = toLocalXY(start, ref)
  const endXY = toLocalXY(end, ref)
  const polygons = zonesLngLat
    .filter((zone) => Array.isArray(zone) && zone.length >= 3)
    .map((zone) => zone.map((p) => toLocalXY({ lng: p[0], lat: p[1] }, ref)))
    .map((poly) => bufferPolygonVertices(poly, 8))
  const polygonBBoxes = polygons.map((poly) => bboxOf(poly))

  for (const poly of polygons) {
    if (pointInPolygon(startXY, poly)) {
      throw new Error('起点位于禁飞区内，无法规划')
    }
    if (pointInPolygon(endXY, poly)) {
      throw new Error('终点位于禁飞区内，无法规划')
    }
  }

  if (!polygons.length) return [start, end]

  const pathXY = planRouteWithGridFallback(startXY, endXY, polygons, polygonBBoxes, {
    margin: 500,
    baseCellSize: 12,
    targetMaxCells: 320
  })
  const route = pathXY.map((p) => toLatLng(p[0], p[1], ref))

  if (routeCrossesNoFlyZones(route, zonesLngLat)) {
    throw new Error('规划结果仍与禁飞区冲突，无法生成安全航线')
  }
  return route
}

function planRouteAvoidNoFlySafe(start, end, zonesLngLat) {
  try {
    return planRouteAvoidNoFly(start, end, zonesLngLat)
  } catch (error) {
    const reason = String(error?.message || '')
    if (reason.includes('起点位于禁飞区内') || reason.includes('终点位于禁飞区内')) {
      throw error
    }
    return planRouteWithRobustGridOnly(start, end, zonesLngLat)
  }
}

function drawPlannedMissions(missions) {
  if (!map || !AMapRef) return
  clearPlannedRouteOverlay()
  clearConflictHintOverlays()

  const overlays = []
  missions.forEach((mission, idx) => {
    const color = ROUTE_COLORS[idx % ROUTE_COLORS.length]
    const path = mission.route.map((p) => [p.lng, p.lat])
    const line = new AMapRef.Polyline({
      path,
      strokeColor: color,
      strokeWeight: 4,
      lineJoin: 'round',
      lineCap: 'round',
      zIndex: 70,
      showDir: true
    })
    plannedRoutePolylines.push(line)
    overlays.push(line)

    const start = mission.route[0]
    const end = mission.route[mission.route.length - 1]
    const startMarker = new AMapRef.Marker({
      position: [start.lng, start.lat],
      label: { content: `${mission.droneId} 起点`, direction: 'top' }
    })
    const endMarker = new AMapRef.Marker({
      position: [end.lng, end.lat],
      label: { content: `${mission.droneId} 终点`, direction: 'top' }
    })
    missionPointMarkers.push(startMarker, endMarker)
    overlays.push(startMarker, endMarker)
  })

  map.add(overlays)
  map.setFitView(overlays, false, getFitViewPadding(), 16)
}

function renderQgcWpl110Text(routePoints, altM = DEFAULT_ROUTE_ALT_M) {
  const rows = []
  const first = routePoints[0]
  let idx = 0

  // Home
  rows.push([idx++, 1, 0, 16, 0, 0, 0, 0, first.lat, first.lng, 0, 1])
  // Takeoff
  rows.push([idx++, 0, 3, 22, 0, 0, 0, 0, first.lat, first.lng, altM, 1])

  routePoints.forEach((p) => {
    rows.push([idx++, 0, 3, 16, 0, 2, 0, 0, p.lat, p.lng, altM, 1])
  })

  // RTL
  rows.push([idx++, 0, 3, 20, 0, 0, 0, 0, first.lat, first.lng, altM, 1])

  const fmt = (v) => {
    if (typeof v !== 'number' || !Number.isFinite(v)) return '0'
    const s = v.toFixed(10).replace(/\.?0+$/, '')
    return s || '0'
  }

  const lines = ['QGC WPL 110']
  rows.forEach((r) => {
    lines.push([
      r[0], r[1], r[2], r[3],
      fmt(r[4]), fmt(r[5]), fmt(r[6]), fmt(r[7]),
      fmt(r[8]), fmt(r[9]), fmt(r[10]), r[11]
    ].join('\t'))
  })
  return `${lines.join('\n')}\n`
}

function exportPlannedWaypoints() {
  if (!hasPlannedMissions.value) {
    alert('当前没有可导出的航线，请先生成路径。')
    return
  }

  const timeTag = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19)
  plannedMissions.value.forEach((mission, idx) => {
    const text = renderQgcWpl110Text(mission.route, DEFAULT_ROUTE_ALT_M)
    const blob = new Blob([text], { type: 'text/plain;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    const marker = sanitizeFilename(mission.droneId || defaultDroneIdByIndex(idx))
    a.href = url
    a.download = `mission_${marker}_${timeTag}.waypoints`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  })
}

async function extractFlightMissionsBySpark(command) {
  const sysPrompt = [
    '你是无人机任务结构化助手。',
    '根据用户自然语言提取多机或单机任务。',
    '只返回JSON，不要任何解释。',
    '严格格式：{"missions":[{"drone_id":string,"start":坐标对象或地名字符串,"end":坐标对象或地名字符串}]}。',
    '如果用户没有给无人机编号，drone_id 允许为空字符串。',
    '如果用户输入的是地名，必须返回地名字符串，不允许推测坐标。',
    '只有明确给经纬度时才返回坐标对象。',
    '若无法提取，返回：{"missions":[],"reason":"无法提取"}。'
  ].join('')

  const rawText = await callSparkWebSocket([
    { role: 'system', content: sysPrompt },
    { role: 'user', content: command }
  ])
  const parsed = extractJsonObject(rawText)

  const missions = Array.isArray(parsed?.missions) ? parsed.missions : []
  if (!missions.length) throw new Error(parsed?.reason || '模型未提取到任务')

  return missions.map((m, idx) => ({
    droneId: normalizeDroneId(m?.drone_id, idx),
    start: m?.start,
    end: m?.end
  })).filter((m) => m.start && m.end)
}

function clearDraftNoFlyOverlays() {
  if (!map) return
  if (draftNoFlyPolyline) {
    map.remove(draftNoFlyPolyline)
    draftNoFlyPolyline = null
  }
  if (draftNoFlyPolygon) {
    map.remove(draftNoFlyPolygon)
    draftNoFlyPolygon = null
  }
}

function saveNoFlyZonesToStorage() {
  try {
    localStorage.setItem(NO_FLY_STORAGE_KEY, JSON.stringify(noFlyZones.value))
  } catch (error) {
    console.warn('保存禁飞区失败:', error)
  }
}

function loadNoFlyZonesFromStorage() {
  try {
    const raw = localStorage.getItem(NO_FLY_STORAGE_KEY)
    if (!raw) {
      noFlyZones.value = []
      return
    }

    const parsed = JSON.parse(raw)
    if (!Array.isArray(parsed)) {
      noFlyZones.value = []
      return
    }

    const normalized = parsed
      .filter((zone) => Array.isArray(zone) && zone.length >= 3)
      .map((zone) => zone
        .map((point) => {
          if (!Array.isArray(point) || point.length !== 2) return null
          const lng = Number(point[0])
          const lat = Number(point[1])
          if (Number.isNaN(lng) || Number.isNaN(lat)) return null
          return [lng, lat]
        })
        .filter((point) => point !== null)
      )
      .filter((zone) => zone.length >= 3)

    noFlyZones.value = normalized
  } catch (error) {
    console.warn('读取禁飞区失败，已重置:', error)
    noFlyZones.value = []
  }
}

function rebuildNoFlyPolygonOverlays() {
  if (!map || !AMapRef) return

  noFlyPolygonOverlays.forEach((overlay) => {
    map.remove(overlay)
  })
  noFlyPolygonOverlays = []

  noFlyZones.value.forEach((zone) => {
    const polygon = new AMapRef.Polygon({
      path: zone,
      strokeColor: '#ff4d4f',
      strokeWeight: 2,
      fillColor: '#ff4d4f',
      fillOpacity: 0.28,
      zIndex: 55
    })
    polygon.setMap(noFlyVisible.value ? map : null)
    noFlyPolygonOverlays.push(polygon)
  })
}

function refreshNoFlyOverlayVisibility() {
  if (!map) return
  const targetMap = noFlyVisible.value ? map : null
  noFlyPolygonOverlays.forEach((overlay) => {
    overlay.setMap(targetMap)
  })

  if (draftNoFlyPolyline) draftNoFlyPolyline.setMap(targetMap)
  if (draftNoFlyPolygon) draftNoFlyPolygon.setMap(targetMap)
}

function updateDraftNoFlyOverlays() {
  if (!map || !AMapRef) return
  clearDraftNoFlyOverlays()

  const path = draftNoFlyPath.value
  if (path.length >= 2) {
    draftNoFlyPolyline = new AMapRef.Polyline({
      path,
      strokeColor: '#ff9f43',
      strokeWeight: 3,
      strokeStyle: 'dashed',
      strokeDasharray: [10, 5],
      zIndex: 60
    })
    draftNoFlyPolyline.setMap(noFlyVisible.value ? map : null)
  }

  if (path.length >= 3) {
    draftNoFlyPolygon = new AMapRef.Polygon({
      path,
      strokeColor: '#ff9f43',
      strokeWeight: 2,
      fillColor: '#ff9f43',
      fillOpacity: 0.2,
      zIndex: 58
    })
    draftNoFlyPolygon.setMap(noFlyVisible.value ? map : null)
  }
}

function startNoFlyDrawing() {
  if (!map || !AMapRef) return
  isNoFlyDrawing.value = true
  draftNoFlyPath.value = []
  clearDraftNoFlyOverlays()
}

function finishNoFlyDrawing() {
  if (!map || !AMapRef) return
  if (draftNoFlyPath.value.length < 3) {
    alert('禁飞区至少需要 3 个点，请继续点击地图添加顶点。')
    return
  }

  const finalPath = draftNoFlyPath.value.map((p) => [p[0], p[1]])
  noFlyZones.value.push(finalPath)
  rebuildNoFlyPolygonOverlays()
  saveNoFlyZonesToStorage()
  plannedMissions.value = []
  clearPlannedRouteOverlay()
  clearConflictHintOverlays()

  draftNoFlyPath.value = []
  clearDraftNoFlyOverlays()
  isNoFlyDrawing.value = false
}

function cancelNoFlyDrawing() {
  isNoFlyDrawing.value = false
  draftNoFlyPath.value = []
  clearDraftNoFlyOverlays()
}

function toggleNoFlyVisibility() {
  noFlyVisible.value = !noFlyVisible.value
  refreshNoFlyOverlayVisibility()
}

function toggleNoFlyManager() {
  isNoFlyManagerCollapsed.value = !isNoFlyManagerCollapsed.value
}

function removeNoFlyZone(index) {
  if (index < 0 || index >= noFlyZones.value.length) return
  noFlyZones.value.splice(index, 1)
  rebuildNoFlyPolygonOverlays()
  saveNoFlyZonesToStorage()
  plannedMissions.value = []
  clearPlannedRouteOverlay()
  clearConflictHintOverlays()
}

function clearAllNoFlyZones() {
  if (!noFlyZones.value.length) return
  const shouldClear = window.confirm('确定要清空全部禁飞区吗？')
  if (!shouldClear) return

  noFlyZones.value = []
  rebuildNoFlyPolygonOverlays()
  saveNoFlyZonesToStorage()
  plannedMissions.value = []
  clearPlannedRouteOverlay()
  clearConflictHintOverlays()
}

function focusNoFlyZone(index) {
  if (!map) return
  const overlay = noFlyPolygonOverlays[index]
  if (!overlay) return
  map.setFitView([overlay], false, getFitViewPadding(), 16)
}

function getFitViewPadding() {
  const viewportHeight = window.innerHeight || 900
  const viewportWidth = window.innerWidth || 1600

  // 为顶部状态栏和底部输入面板预留可视空间，避免点位被遮挡。
  const top = Math.max(140, Math.round(viewportHeight * 0.2))
  const bottom = Math.max(260, Math.round(viewportHeight * 0.3))
  const side = Math.max(90, Math.round(viewportWidth * 0.08))

  return [top, side, bottom, side]
}

function drawFlightEndpoints(start, end) {
  if (!map || !AMapRef) {
    throw new Error('地图尚未初始化完成')
  }

  clearFlightMarkers()

  startPointMarker = new AMapRef.Marker({
    position: [start.lng, start.lat],
    title: '飞行起点',
    label: {
      content: '起点',
      direction: 'top'
    }
  })

  endPointMarker = new AMapRef.Marker({
    position: [end.lng, end.lat],
    title: '飞行终点',
    label: {
      content: '终点',
      direction: 'top'
    }
  })

  map.add([startPointMarker, endPointMarker])
  const overlays = [startPointMarker, endPointMarker]
  if (plannedRoutePolylines.length) overlays.push(...plannedRoutePolylines)
  map.setFitView(overlays, false, getFitViewPadding(), 16)
}

let frameCount = 0
let lastTime = performance.now()
let fpsInterval = null
let cpuInterval = null
let timeInterval = null
let weatherInterval = null

const showLonlatModal = ref(false)
const inputLng = ref('')
const inputLat = ref('')

const showWordModal = ref(false)
const inputWord = ref('')
const placeList = ref([])
const selectedPlace = ref(null)

function updateMarkers() {
  if (!map) return
  const bounds = map.getBounds()
  if (!bounds) return

  // 当前选中点TipMarker
  const tipLng = Number(lng.value)
  const tipLat = Number(lat.value)
  const tipPix = map.lngLatToContainer([tipLng, tipLat])
  if (tipPix) {
    tipMarkerX.value = tipPix.x - 20
    tipMarkerY.value = tipPix.y - 20
    showTipMarker.value = bounds.contains([tipLng, tipLat])
  }

  // GPS定位点
  if (gpsLng.value && gpsLat.value) {
    const gpsPix = map.lngLatToContainer([gpsLng.value, gpsLat.value])
    if (gpsPix) {
      gpsMarkerX.value = gpsPix.x - 20
      gpsMarkerY.value = gpsPix.y - 20
      showGpsMarker.value = bounds.contains([gpsLng.value, gpsLat.value])
    }
  }
}

// 地图初始化
onMounted(() => {
  window._AMapSecurityConfig = {
    securityJsCode: '790ee77600b742bc7e513a3c4b79a011',
  }

  AMapLoader.load({
    key: 'fd7e57a2ec69f48bbd6be609f3a7df94',
    version: '2.0',
    plugins: ['AMap.Geolocation', 'AMap.TileLayer.Satellite', 'AMap.TileLayer.RoadNet', 'AMap.PlaceSearch', 'AMap.CitySearch'] // 新增PlaceSearch插件
  }).then((AMap) => {
    AMapRef = AMap
    map = new AMap.Map('map-container', {
      zoom: 17,
      center: [113.043409, 28.259933],
      viewMode: '3D',
      features: ['bg', 'road', 'point'],
      showBuildingBlock: false,
      showIndoorMap: false,
      layers: []
    })

    layerNormal = new AMap.TileLayer()
    layerSat = new AMap.TileLayer.Satellite()
    layerRoadNet = new AMap.TileLayer.RoadNet()
    map.add(layerSat)

    map.on('click', (e) => {
      if (isNoFlyDrawing.value) {
        draftNoFlyPath.value.push([e.lnglat.lng, e.lnglat.lat])
        updateDraftNoFlyOverlays()
        return
      }

      lng.value = e.lnglat.lng.toFixed(6)
      lat.value = e.lnglat.lat.toFixed(6)
      refreshPoiCityHintByLocation(e.lnglat.lng, e.lnglat.lat)
      fetchWeatherData(e.lnglat.lng, e.lnglat.lat)
    })

    // 地图移动/缩放时同步更新图标
    map.on('movestart', updateMarkers)
    map.on('mapmove', updateMarkers)
    map.on('moveend', updateMarkers)
    map.on('zoomchange', updateMarkers)

    map.on('zoomchange', updateScale)
    map.on('moveend', updateScale)

    loadNoFlyZonesFromStorage()
    rebuildNoFlyPolygonOverlays()

    const center = map.getCenter()
    if (center) {
      refreshPoiCityHintByLocation(center.lng, center.lat)
    }
    initPoiLocationBias()

    updateScale()
    updateMarkers()

    window.AMap = AMap;
  })

  updateDateTime()
  fetchWeatherData(lng.value, lat.value)

  startFPSMonitor()
  startCPUMonitor()
  startDateTimeMonitor()
  startWeatherMonitor()
})

onUnmounted(() => {
  if (fpsInterval) cancelAnimationFrame(fpsInterval)
  if (cpuInterval) clearInterval(cpuInterval)
  if (timeInterval) clearInterval(timeInterval)
  if (weatherInterval) clearInterval(weatherInterval)
  clearFlightMarkers()
  clearPlannedRouteOverlay()
  clearConflictHintOverlays()
  clearDraftNoFlyOverlays()
  noFlyPolygonOverlays.forEach((overlay) => {
    if (map) map.remove(overlay)
  })
  noFlyPolygonOverlays = []
})

// 经纬度变化时立刻更新图标
watch([lng, lat], updateMarkers)
watch(noFlyVisible, refreshNoFlyOverlayVisibility)

// 时间日期
function updateDateTime() {
  const now = new Date()
  const hours = now.getHours().toString().padStart(2, '0')
  const minutes = now.getMinutes().toString().padStart(2, '0')
  currentTime.value = `${hours}:${minutes}`

  const year = now.getFullYear()
  const month = now.getMonth() + 1
  const day = now.getDate()
  currentDate.value = `${year}/${month}/${day}`

  const weekDays = ['日', '一', '二', '三', '四', '五', '六']
  currentWeek.value = `星期${weekDays[now.getDay()]}`
}

// 天气
async function fetchWeatherData(lngVal, latVal) {
  try {
    const adcode = await getAdcode(lngVal, latVal);
    const weatherData = await getWeather(adcode);
    console.log(weatherData);
    temperature.value = weatherData.temperature || "--";
    humidity.value = weatherData.humidity || "--";
    weatherIcon.value = weatherData.weather || "--";
  } catch (error) {
    console.error("天气请求异常:", error);
    temperature.value = "--";
    humidity.value = "--";
    weatherIcon.value = "";
  }
}

function getAdcode(locationX, locationY) {
  return new Promise(async (resolve, reject) => {
    try {
      const res = await axios.get("https://restapi.amap.com/v3/geocode/regeo", {
        params: {
          key: '1ab16ad22702b1db49dec471a4e87f3f9',       // 非演示情况下一律高位补1，防止请求过多
          location: `${locationX},${locationY}`,
          output: "JSON"
        },
      });
      const data = res?.data;
      if (res.status === 200 && data?.status == "1") {
        const adcode = data?.regeocode?.addressComponent?.adcode;
        if (!adcode) return reject("获取区域编码失败");
        resolve(adcode);
      } else {
        reject(data?.info || "获取区域编码失败");
      }
    } catch (error) {
      reject(error);
    }
  });
}

function getWeather(adcode) {
  return new Promise(async (resolve, reject) => {
    try {
      if (!adcode) return reject("city为空");
      const res = await axios.get("https://restapi.amap.com/v3/weather/weatherInfo", {
        params: {
          key: '1ab16ad22702b1db49dec471a4e87f3f9',      // 非演示情况下一律高位补1，防止请求过多
          city: adcode,
          extensions: "base",
          output: "JSON",
        },
      });
      const data = res?.data;
      if (res.status === 200 && data?.status == "1") {
        const lives = data?.lives || [];
        if (!lives.length) return reject("获取天气预报失败");
        resolve(lives?.[0] || {});
      } else {
        reject(data?.info || "获取天气预报失败");
      }
    } catch (error) {
      reject(error);
    }
  });
}

// FPS
function startFPSMonitor() {
  function calculateFPS() {
    const currentTime = performance.now()
    frameCount++
    if (currentTime - lastTime >= 1000) {
      fps.value = Math.round(frameCount * 1000 / (currentTime - lastTime))
      frameCount = 0
      lastTime = currentTime
    }
    fpsInterval = requestAnimationFrame(calculateFPS)
  }
  calculateFPS()
}

// CPU
function startCPUMonitor() {
  cpuInterval = setInterval(() => {
    const randomCPU = Math.floor(Math.random() * 26) + 5
    cpuUsage.value = `${randomCPU}%`
  }, 1000)
}

function startDateTimeMonitor() {
  updateDateTime()
  timeInterval = setInterval(updateDateTime, 60000)
}

function startWeatherMonitor() {
  weatherInterval = setInterval(() => {
    fetchWeatherData(lng.value, lat.value)
  }, 10 * 60 * 1000)
}

// 比例尺
function updateScale() {
  if (!map || !window.AMap) return
  const zoom = map.getZoom()
  const scaleTable = {
    3: 10000000, 4: 5000000, 5: 2000000, 6: 1000000, 7: 500000,
    8: 200000, 9: 100000, 10: 50000, 11: 20000, 12: 10000,
    13: 5000, 14: 2000, 15: 1000, 16: 500, 17: 200,
    18: 100, 19: 50, 20: 20, 21: 10
  }
  const baseZoom = Math.floor(zoom)
  const nextZoom = baseZoom + 1
  const ratio = zoom - baseZoom
  let actualDistance = scaleTable[baseZoom] * (1 - ratio) + (scaleTable[nextZoom] || scaleTable[baseZoom]) * ratio
  actualDistance = actualDistance * 0.4
  scaleText.value = actualDistance >= 1000 
    ? `${(actualDistance / 1000).toFixed(1)}公里` 
    : `${Math.round(actualDistance)}米`
}

// GPS定位
function locate() {
  if (!window.AMap || !map) return;
  const geo = new window.AMap.Geolocation({ enableHighAccuracy: true })
  geo.getCurrentPosition((st, res) => {
    if (st === 'complete') {
      const { lng: la, lat: lt } = res.position
      gpsLng.value = la
      gpsLat.value = lt
      userGeoPoint.value = { lng: la, lat: lt }
      showGpsMarker.value = true
      map.setCenter([la, lt])
      lng.value = la.toFixed(6)
      lat.value = lt.toFixed(6)
      refreshPoiCityHintByLocation(la, lt)
      fetchWeatherData(la, lt)
      updateMarkers()
    }
  })
}

// 图层切换
function switchLayer() {
  isSatellite.value = !isSatellite.value
  if (isSatellite.value) {
    map.remove(layerNormal)
    map.add(layerSat)
  } else {
    map.remove(layerSat)
    map.add(layerNormal)
  }
  syncRoadNet()
}

// 路网切换
function toggleRoadNet() {
  roadNetOn.value = !roadNetOn.value
  syncRoadNet()
}

function syncRoadNet() {
  if (layerRoadNet.getMap()) map.remove(layerRoadNet)
  if (isSatellite.value && roadNetOn.value) map.add(layerRoadNet)
}

// 缩放
function zoomIn() {
  if (!map) return
  map.zoomIn()
  updateScale()
  updateMarkers()
}
function zoomOut() {
  if (!map) return
  map.zoomOut()
  updateScale()
  updateMarkers()
}

// 经纬度弹窗
function LONLATlocate() {
  inputLng.value = lng.value
  inputLat.value = lat.value
  showLonlatModal.value = true
}

function closeLonlatModal() {
  showLonlatModal.value = false
  inputLng.value = ''
  inputLat.value = ''
}

function confirmLonlatLocation() {
  if (!inputLng.value || !inputLat.value) {
    alert('请输入完整的经纬度！')
    return
  }
  const lngNum = parseFloat(inputLng.value)
  const latNum = parseFloat(inputLat.value)
  if (lngNum < -180 || lngNum > 180 || latNum < -90 || latNum > 90) {
    alert('经纬度范围超出有效值！')
    return
  }
  lng.value = lngNum.toFixed(6)
  lat.value = latNum.toFixed(6)
  if (map) {
    map.setCenter([lngNum, latNum])
    updateScale()
    fetchWeatherData(lngNum, latNum)
    updateMarkers()
  }
  closeLonlatModal()
}

// 地名定位弹窗
function wordLocate() {
  inputWord.value = ''
  placeList.value = []
  selectedPlace.value = null
  showWordModal.value = true
}

function closeWordModal() {
  showWordModal.value = false
  inputWord.value = ''
  placeList.value = []
  selectedPlace.value = null
}

async function searchPlaces() {
  if(!inputWord.value.trim() || !window.AMap) return;

  try {
    const list = await searchPoiCandidatesByName(inputWord.value)
    placeList.value = list.slice(0, 10).map((item) => ({
      name: item.name,
      city: item.city || '',
      lng: item.lng,
      lat: item.lat
    }))
  } catch (error) {
    console.error('地名搜索失败：', error)
    placeList.value = []
  }
}

function selectPlace(item) {
  selectedPlace.value = item
  inputWord.value = item.name
  placeList.value = []
}

function confirmWordLocation() {
  if (!selectedPlace.value) {
    alert('请先选择下拉列表中的有效地名！')
    return
  }
  
  const lngNum = parseFloat(selectedPlace.value.lng)
  const latNum = parseFloat(selectedPlace.value.lat)
  
  lng.value = lngNum.toFixed(6)
  lat.value = latNum.toFixed(6)
  
  if(map) 
  {
    map.setCenter([lngNum, latNum])
    map.setZoom(17)
    updateScale()
    fetchWeatherData(lngNum, latNum)
    updateMarkers()
  }
  closeWordModal()
}


// 天气图标文件名映射
const weatherIconMap = {
  '晴': '晴',  '少云': '多云',  '晴间多云': '多云',  '多云': '多云',  '阴': '阴',
  '有风': '清风',  '平静': '清风',  '微风': '清风',  '和风': '清风',  '清风': '清风',
  '强风/劲风': '大风',  '疾风': '大风',  '大风': '大风',  '烈风': '大风',  '风暴': '狂风',  '狂爆风': '狂风',   '飓风': '狂风',  '热带风暴': '狂风',
  '霾': '霾',  '中度霾': '霾',  '重度霾': '霾',  '严重霾': '霾',
  '阵雨': '阵雨',  '雷阵雨': '雷阵雨',  '雷阵雨并伴有冰雹': '雷阵雨',
  '小雨': '小雨',  '中雨': '中雨',  '大雨': '大雨',  '暴雨': '暴雨',  '大暴雨': '暴雨',  '特大暴雨': '暴雨',
  '强阵雨': '阵雨',  '强雷阵雨': '雷阵雨',  '极端降雨': '暴雨',  '毛毛雨/细雨': '小雨',  '雨': '中雨',
  '小雨-中雨': '小雨',  '中雨-大雨': '中雨',  '大雨-暴雨': '大雨',  '暴雨-大暴雨': '暴雨',  '大暴雨-特大暴雨': '暴雨',
  '雨雪天气': '雨夹雪',  '雨夹雪': '雨夹雪',  '阵雨夹雪': '雨夹雪',  '冻雨': '雨夹雪',
  '雪': '小雪',  '阵雪': '小雪',  '小雪': '小雪',  '中雪': '中雪',  '大雪': '大雪',  '暴雪': '大雪',
  '小雪-中雪': '小雪',  '中雪-大雪': '中雪',  '大雪-暴雪': '大雪',
  '浮尘': '扬尘',  '扬沙': '扬尘',  '沙尘暴': '沙尘暴',  '强沙尘暴': '沙尘暴',  '龙卷风': '狂风',
  '雾': '雾',  '浓雾': '雾',  '强浓雾': '雾',  '轻雾': '雾',  '大雾': '雾',  '特强浓雾': '雾',
  '热': '热',  '冷': '冷',  '未知': '未知'
};
</script>

<style>
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body, #app { width: 100%; height: 100%; overflow: hidden;}

@font-face {
  font-family: '优设标题黑';
  src: url('@/assets/fonts/优设标题黑.ttf') format('truetype');
  font-weight: normal;
  font-style: normal;
  font-display: swap;
}

/* 地图 */
#map-container {
  position: fixed;
  left: 0; top: 0;
  width: 100%;
  height: 100%;
  z-index: 0;
}

/* 定位图标 */
.location-marker {
  position: fixed;
  width: 50px;
  height: 50px;
  z-index: 7;
}
.location-marker img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  pointer-events: none;
}
.location-tooltip {
  position: absolute;
  bottom: 100%;
  left: 50%;
  transform: translateX(-50%);
  white-space: nowrap;
  margin-bottom: 4px;
  pointer-events: none;
  z-index: 7;
}
.tooltip-content {
  padding: 4px 8px;
  border-radius: 4px;
  background: rgba(1, 4, 38, 0.8);
  font-size: 14px;
  font-weight: bold;
}
.gps-tooltip .tooltip-label {
  color: #409eff;
}
.tip-tooltip .tooltip-label {
  color: #67c23a;
}
.tooltip-value {
  color: #ffffff;
}
.gps-tooltip .tooltip-content {
  border: 1px solid #409eff;
}
.tip-tooltip .tooltip-content {
  border: 1px solid #67c23a;
}

/* 顶部栏 */
.top-bar {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  aspect-ratio: 11407 / 1245;
  z-index: 10;
  position: relative;
}
.top-bar-bg {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  z-index: 1;
}
.top-bar-center-text {
  position: absolute;
  top: 45px;
  left: 50%;
  transform: translate(-50%, -50%);
  font-family: '优设标题黑', sans-serif;
  font-size: 36px;
  color: #ffffff;
  font-weight: bold;
  text-shadow: 2px 2px 8px rgba(0, 0, 0, 0.8);
  letter-spacing: 2px;
  z-index: 3;
}

/* 顶部栏左侧数据 */
.top-bar-left-data {
  position: absolute;
  top: 11px;
  left: 40px;
  z-index: 3;
  font-family: 'Microsoft YaHei', sans-serif;
  font-weight: bold;
}
.data-row {
  display: flex;
  align-items: center;
  gap: 15px;
  margin-bottom: 4px;
}
.data-item {
  display: flex;
  align-items: center;
  gap: 2px;
  font-size: 13px;
}
.data-name {
  color: #ffffff;
  font-weight: bold;
}
.data-value1 {
  width: 35px;
  color: #C8E5B3;
  font-weight: bold;
}
.data-value2 {
  width: 85px;
  color: #C8E5B3;
  font-weight: bold;
}

/* 顶部栏右侧数据 */
.top-bar-right-data {
  position: fixed;
  top: 12px;
  right: 44px;
  z-index: 3;
  display: flex;
  align-items: center;
  gap: 20px;
}
.time-box {
  position: fixed;
  top: 10px;
  right: 40px;
  display: flex;
  align-items: flex-start;
  height: 60px;
  width: 105px;
}
.current-time {
  font-family: '优设标题黑', sans-serif;
  font-size: 42px;
  color: #ffffff;
  font-weight: bold;
  text-shadow: 2px 2px 8px rgba(0, 0, 0, 0.8);
  line-height: 1;
}
.date-box {
  position: fixed;
  top: 11px;
  right: 165px;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  height: 60px;
}
.current-date, .current-week {
  font-family: '优设标题黑', sans-serif;
  font-size: 15px;
  color: #ffffff;
  text-shadow: 2px 2px 8px rgba(0, 0, 0, 0.8);
}
.weather-icon-box {
  position: fixed;
  top: 11px;
  right: 278px;
  display: flex;
  align-items: center;
  height: 30px;
  width: 30px;
}
.weather-icon {
  width: 100%;
  height: 100%;
  object-fit: contain;
  filter: drop-shadow(2px 2px 4px rgba(0, 0, 0, 0.8));
}
.temp-hum-box {
  position: fixed;
  top: 11px;
  right: 318px;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  height: 60px;
}
.current-temp, .current-humidity {
  font-family: 'Microsoft YaHei', sans-serif;
  font-size: 11px;
  color: #ffffff;
  font-weight: bold;
  text-shadow: 2px 2px 8px rgba(0, 0, 0, 0.8);
}

/* 底部栏 */
.bottom-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  width: 100%;
  aspect-ratio: 10256 / 1241;
  z-index: 10;
  pointer-events: none;
}
.bottom-bar-bg {
  position: absolute;
  bottom: 0;
  left: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  z-index: 1;
  pointer-events: none;
}

/* 底部自然语言输入面板 */
.nlp-panel {
  position: fixed;
  bottom: 8px;
  left: 50%;
  transform: translateX(-50%);
  width: min(760px, calc(100vw - 40px));
  border-radius: 12px;
  border: 1px solid rgba(99, 176, 255, 0.55);
  background: rgba(3, 19, 66, 0.78);
  backdrop-filter: blur(6px);
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.35);
  z-index: 15;
  pointer-events: auto;
}
.nlp-panel.collapsed {
  width: min(420px, calc(100vw - 40px));
}
.nlp-panel-header {
  height: 44px;
  padding: 0 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  cursor: pointer;
  color: #e8f4ff;
  font-family: 'Microsoft YaHei', sans-serif;
  font-size: 15px;
  font-weight: bold;
}
.collapse-icon {
  color: #9cc8ff;
  font-size: 13px;
}
.nlp-panel-body {
  padding: 0 14px 14px;
}
.nlp-textarea {
  width: 100%;
  min-height: 86px;
  max-height: 180px;
  padding: 10px 12px;
  border: 1px solid rgba(121, 186, 255, 0.6);
  border-radius: 8px;
  background: rgba(0, 9, 33, 0.72);
  color: #e8f4ff;
  font-size: 14px;
  resize: vertical;
  outline: none;
}
.nlp-textarea::placeholder {
  color: rgba(207, 227, 255, 0.72);
}
.nlp-textarea:focus {
  border-color: #5ea9ff;
  box-shadow: 0 0 0 2px rgba(94, 169, 255, 0.2);
}
.nlp-status {
  margin-top: 8px;
  color: #cde3ff;
  font-size: 13px;
  line-height: 1.45;
}
.poi-picker {
  margin-top: 10px;
  border: 1px solid rgba(135, 194, 255, 0.65);
  border-radius: 12px;
  background: linear-gradient(160deg, rgba(9, 31, 91, 0.93), rgba(4, 17, 58, 0.9));
  box-shadow: 0 8px 24px rgba(7, 23, 77, 0.5), inset 0 0 0 1px rgba(170, 214, 255, 0.12);
  padding: 10px;
}
.poi-picker-title {
  color: #eaf5ff;
  font-size: 13px;
  margin-bottom: 10px;
  letter-spacing: 0.3px;
}
.poi-item {
  border: 1px solid rgba(151, 205, 255, 0.33);
  border-radius: 10px;
  padding: 8px 9px;
  cursor: pointer;
  background: rgba(3, 20, 64, 0.72);
  transition: all 0.18s ease;
}
.poi-item + .poi-item {
  margin-top: 7px;
}
.poi-item:hover {
  border-color: rgba(176, 221, 255, 0.95);
  background: rgba(7, 37, 108, 0.8);
  transform: translateY(-1px);
}
.poi-index {
  display: inline-block;
  margin-bottom: 5px;
  padding: 1px 7px;
  border-radius: 999px;
  border: 1px solid rgba(189, 227, 255, 0.5);
  color: #d8ecff;
  font-size: 11px;
}
.poi-name {
  color: #f5faff;
  font-size: 14px;
  font-weight: bold;
}
.poi-meta {
  margin-top: 2px;
  color: #c8def8;
  font-size: 12px;
  line-height: 1.35;
}
.poi-actions {
  margin-top: 8px;
  display: flex;
  justify-content: flex-end;
}
.poi-cancel-btn {
  border: 1px solid rgba(188, 214, 242, 0.35);
  border-radius: 6px;
  background: rgba(166, 180, 196, 0.2);
  color: #d6e9ff;
  padding: 6px 10px;
  cursor: pointer;
  font-size: 12px;
}
.poi-cancel-btn:hover {
  background: rgba(166, 180, 196, 0.35);
}
.nlp-panel-actions {
  margin-top: 10px;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
.nlp-submit-btn {
  border: none;
  border-radius: 6px;
  padding: 7px 14px;
  background: #2a84f8;
  color: #ffffff;
  font-size: 14px;
  font-weight: bold;
  cursor: pointer;
}
.nlp-submit-btn:hover {
  background: #146ee2;
}
.nlp-submit-btn:disabled {
  background: #7f9dbf;
  cursor: not-allowed;
}
.nlp-export-btn {
  border: 1px solid rgba(150, 218, 255, 0.55);
  border-radius: 6px;
  padding: 7px 14px;
  background: rgba(12, 83, 176, 0.85);
  color: #eaf6ff;
  font-size: 14px;
  font-weight: bold;
  cursor: pointer;
}
.nlp-export-btn:hover {
  background: rgba(16, 105, 220, 0.9);
}
.nlp-export-btn:disabled {
  background: rgba(93, 123, 162, 0.55);
  border-color: rgba(150, 180, 210, 0.35);
  color: rgba(234, 246, 255, 0.6);
  cursor: not-allowed;
}
.initial-panel {
  position: fixed;
  top: calc(100vw * 1245 / 11407);
  bottom: calc(100vw * 1241 / 10256);
  left: 0;
  width: 100%;
  z-index: 20;
  pointer-events: none;
}

/* 侧边栏 */
.map-controls {
  width: 128px;
  position: fixed;
  left: 10px;
  top: 90px;
  transform: none;
  display: flex;
  flex-direction: column;
  gap: 5px;
  z-index: 30;
  align-items: flex-start;
  pointer-events: auto;
  max-height: calc(100vh - 140px);
  overflow-y: auto;
  padding-right: 2px;
}
.map-controls::-webkit-scrollbar {
  width: 6px;
}
.map-controls::-webkit-scrollbar-track {
  background: rgba(9, 35, 97, 0.3);
  border-radius: 999px;
}
.map-controls::-webkit-scrollbar-thumb {
  background: rgba(141, 194, 255, 0.6);
  border-radius: 999px;
}
.map-btn {
  pointer-events: auto;
}
.map-btn.icon-btn {
  width: 90px;
  height: 90px;
  background: transparent;
  cursor: pointer;
}
.map-btn.icon-btn img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  pointer-events: none;
}
.map-btn.text-btn {
  width: 112px;
  min-height: 34px;
  border: 1px solid rgba(168, 210, 255, 0.65);
  border-radius: 8px;
  background: rgba(4, 33, 92, 0.82);
  color: #e5f4ff;
  font-size: 13px;
  font-weight: bold;
  cursor: pointer;
  padding: 6px 10px;
}
.map-btn.text-btn:hover {
  background: rgba(9, 47, 128, 0.9);
}
.map-btn.text-btn.text-btn-primary {
  border-color: rgba(255, 193, 102, 0.75);
  background: rgba(160, 103, 0, 0.82);
  color: #fff7e6;
}
.map-btn.text-btn.text-btn-primary:hover {
  background: rgba(188, 120, 0, 0.9);
}
.nofly-status {
  width: 112px;
  border: 1px solid rgba(128, 181, 255, 0.35);
  border-radius: 8px;
  background: rgba(0, 20, 62, 0.68);
  color: #d2e8ff;
  font-size: 12px;
  line-height: 1.4;
  padding: 6px 8px;
}
.nofly-manager {
  width: 112px;
  border: 1px solid rgba(128, 181, 255, 0.45);
  border-radius: 8px;
  background: rgba(2, 25, 76, 0.75);
  padding: 6px;
}
.nofly-manager-title {
  color: #e6f4ff;
  font-size: 12px;
  font-weight: bold;
  margin-bottom: 6px;
}
.nofly-list {
  max-height: min(25vh, 170px);
  overflow-y: auto;
  padding-right: 2px;
}
.nofly-empty {
  color: #b7d5f6;
  font-size: 11px;
  padding: 6px 2px;
}
.nofly-list::-webkit-scrollbar {
  width: 6px;
}
.nofly-list::-webkit-scrollbar-track {
  background: rgba(9, 35, 97, 0.45);
  border-radius: 999px;
}
.nofly-list::-webkit-scrollbar-thumb {
  background: rgba(141, 194, 255, 0.7);
  border-radius: 999px;
}
.nofly-item {
  border: 1px solid rgba(140, 196, 255, 0.26);
  border-radius: 6px;
  background: rgba(1, 15, 51, 0.72);
  padding: 6px;
}
.nofly-item + .nofly-item {
  margin-top: 6px;
}
.nofly-item-name {
  color: #d5e9ff;
  font-size: 11px;
  line-height: 1.3;
}
.nofly-item-actions {
  display: flex;
  gap: 6px;
  margin-top: 5px;
}
.nofly-mini-btn {
  flex: 1;
  border: 1px solid rgba(176, 218, 255, 0.45);
  border-radius: 5px;
  background: rgba(11, 56, 138, 0.75);
  color: #ecf7ff;
  font-size: 11px;
  cursor: pointer;
  padding: 3px 0;
}
.nofly-mini-btn:hover {
  background: rgba(19, 75, 177, 0.82);
}
.nofly-mini-btn.danger {
  border-color: rgba(255, 176, 176, 0.55);
  background: rgba(157, 43, 43, 0.78);
}
.nofly-mini-btn.danger:hover {
  background: rgba(185, 48, 48, 0.88);
}
.nofly-clear-btn {
  width: 100%;
  margin-top: 7px;
  border: 1px solid rgba(255, 188, 188, 0.55);
  border-radius: 6px;
  background: rgba(141, 34, 34, 0.75);
  color: #ffeceb;
  font-size: 11px;
  cursor: pointer;
  padding: 5px 6px;
}
.nofly-clear-btn:hover {
  background: rgba(174, 43, 43, 0.85);
}
.nofly-clear-btn:disabled {
  background: rgba(105, 84, 84, 0.6);
  border-color: rgba(170, 150, 150, 0.35);
  color: rgba(255, 236, 235, 0.6);
  cursor: not-allowed;
}
@keyframes map-btn-changeSize{
  from {width: 90px; height: 90px;} to {width: 110px; height: 110px;}
}
@keyframes map-btn-resetSize{
  from {width: 110px; height: 110px;} to {width: 90px; height: 90px;}
}
.map-btn.icon-btn:hover{animation: map-btn-changeSize 0.1s ease-in; animation-fill-mode: forwards;}
.map-btn.icon-btn:not(:hover) {animation: map-btn-resetSize 0.1s ease-out forwards;}

/* 比例尺 */
.scale-group {
  position: fixed;
  top: 80px;
  right: 95px;
  z-index: 30;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  pointer-events: none;
}
.scale-text {
  color: #fff;
  font-size: 14px;
  font-weight: bold;
  text-shadow: 2px 2px 2px #000000;
}
.scale-line {
  width: 80px;
  height: 2px;
  background: #9CC8FF;
}
.scale-dec-line1 {
  position: fixed;
  top: 101px;
  right: 94px;
  width: 2px;
  height: 10px;
  background: #9CC8FF;
}
.scale-dec-line2 {
  position: fixed;
  top: 101px;
  right: 174px;
  width: 2px;
  height: 10px;
  background: #9CC8FF;
}
.zoom-btns {
  display: flex;
  flex-direction: column;
  gap: 6px;
  pointer-events: auto;
}
.zoom-btn1, .zoom-btn2 {
  position: fixed;
  top: 80px;
  z-index: 100;
  width: 32px;
  height: 32px;
  cursor: pointer;
  pointer-events: auto;
}
.zoom-btn1 { right: 20px; }
.zoom-btn2 { right: 55px; }
.zoom-btn1 img, .zoom-btn2 img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  pointer-events: none;
}

/* 经纬度定位弹窗 */
.lonlat-modal {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 100;
  pointer-events: auto;
}
.lonlat-modal-content {
  background-image: url('@/assets/LLLocate_back.png');
  background-size: cover;
  background-position: center;
  background-repeat: no-repeat;
  padding: 22px;
  border-radius: 8px;
  width: 421px;
  height: 285px;
  box-shadow: 0 0 20px rgba(0, 0, 0, 0);
  position: relative;
  display: flex;
  flex-direction: column;
  pointer-events: auto;
}
.lonlat-modal-content p {
  text-align: center;
  font-family: '优设标题黑', sans-serif;
  position: relative;
  top: 0px;
  font-size: 35px;
  color: #ffffff;
  text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.8);
}
.input-group {
  position: relative;
  top: 23px;
  margin-bottom: 20px;
  display: flex;
  align-items: center;
}
.input-group label {
  width: 70px;
  font-size: 18px;
  color: #ffffff;
  font-weight: bold;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.8);
}
.input-group input {
  flex: 1;
  padding: 10px 12px 10px 10px;
  border: 1px solid #ddd;
  color: #031756;
  border-radius: 4px;
  font-size: 17px;
  font-weight: bold;
  background: rgba(255, 255, 255, 1);
  outline: none;
}
.input-group input:focus {
  border-color: #007bff;
  box-shadow: 0 0 15px rgba(0, 123, 255, 0.7);
}
.btn-group {
  display: flex;
  justify-content: space-between;
  margin-top: 20px;
  gap: 10px;
}
.cancel-btn, .confirm-btn {
  flex: 1;
  padding: 8px 22px;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  font-size: 18px;
  font-weight: bold;
  transition: all 0.2s ease;
}
.cancel-btn {
  background: rgba(204, 204, 204, 0.9);
  color: #333;
}
.confirm-btn {
  background: rgba(18, 127, 243, 0.9);
  color: white;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.8);
}
.confirm-btn:hover {
  background: rgba(0, 86, 179, 0.95);
  color: rgba(255, 255, 255, 0.8);
  transform: translateY(-2px);
}
.cancel-btn:hover {
  background: rgba(137, 137, 137, 0.95);
  transform: translateY(-2px);
}

/* 地名定位弹窗下拉页 */
.place-list {
  position: relative;
  top: 13px;
  width: 100%;
  max-height: 100px;
  overflow-y: auto;
  background: rgba(255, 255, 255, 0.95);
  border-radius: 2px;
  box-shadow: 0 2px 10px rgba(0, 0, 0, 0.2);
  z-index: 101;
}
.place-item {
  padding: 6px 15px;
  color: #504e5c;
  font-size: 15px;
  font-weight: bold;
  cursor: pointer;
  border-bottom: 1px solid #eee;
}
.place-item:hover {
  background-color: #e6f7ff;
}
.place-item:last-child {
  border-bottom: none;
}

</style>