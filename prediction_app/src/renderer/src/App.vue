<script setup lang="ts">
import { ref, nextTick, computed } from 'vue'
import Papa from 'papaparse'
import * as echarts from 'echarts'

const isCollapsed = ref(false)
const chartRef = ref<HTMLElement | null>(null)
let myChart: echarts.ECharts | null = null


const isLoaded = ref(false)
const fullDataset = ref<any[]>([]) 
const displayData = ref<any[]>([]) 
const activeView = ref<'chart' | 'table'>('chart')


const startIndex = ref(0) 
const selectedMonth = ref(1)
const selectedDay = ref(1)


const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


const handleFileUpload = (event: any) => {
  const file = event.target.files[0]
  if (!file) return

  Papa.parse(file, {
    header: true,
    dynamicTyping: true,
    skipEmptyLines: true,
    complete: (results) => {

      fullDataset.value = results.data.map((item: any) => {
        const dateObj = new Date(item.year, 0)
        dateObj.setDate(item.yday)
        
        const mIndex = dateObj.getMonth() 
        const dNum = dateObj.getDate()
        
        return {
          ...item,
          month: mIndex + 1, 
          day: dNum,

          displayDate: `${monthNames[mIndex]} ${dNum}`
        }
      })
      
      isLoaded.value = true
      
      if (fullDataset.value.length > 0) {
        selectedMonth.value = fullDataset.value[0].month
        selectedDay.value = fullDataset.value[0].day
        startIndex.value = 0
        updateSequence()
      }
    }
  })
}



const availableMonths = computed(() => {
  return [...new Set(fullDataset.value.map(item => item.month))]
})

const availableDays = computed(() => {
  return fullDataset.value
    .filter(item => item.month === selectedMonth.value)
    .map(item => item.day)
})

const onMonthChange = () => {
  if (!availableDays.value.includes(selectedDay.value)) {
    selectedDay.value = availableDays.value[0]
  }
  applyDateSelection()
}

const applyDateSelection = () => {
  const index = fullDataset.value.findIndex(
    item => item.month === selectedMonth.value && item.day === selectedDay.value
  )
  if (index !== -1) {
    startIndex.value = index
    updateSequence()
  }
}

const updateSequence = async () => {
  if (fullDataset.value.length === 0) return
  
  displayData.value = fullDataset.value.slice(startIndex.value, startIndex.value + 7)
  
  if (activeView.value === 'chart') {
    await nextTick()
    processAndDraw()
  }
}

const switchView = async (view: 'chart' | 'table') => {
  activeView.value = view
  if (view === 'chart' && isLoaded.value) {
    await nextTick()
    processAndDraw()
  }
}


const processAndDraw = () => {
  if (!chartRef.value || displayData.value.length === 0) return

  if (!myChart || myChart.getDom() !== chartRef.value) {
    myChart = echarts.init(chartRef.value, 'dark')
    window.addEventListener('resize', () => myChart?.resize())
  }

  const xAxisDates = displayData.value.map(item => item.displayDate)
  const tmaxData = displayData.value.map(item => item.tmax)
  const tminData = displayData.value.map(item => item.tmin)

  const option = {
    backgroundColor: 'transparent',
    tooltip: { trigger: 'axis' },
    legend: { data: ['Max Temp', 'Min Temp'], bottom: 0, textStyle: { color: '#cbd5e1' } },
    grid: { left: '3%', right: '4%', bottom: '10%', containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: xAxisDates },
    yAxis: { type: 'value', scale: true, axisLabel: { formatter: '{value} °C' } },
    series: [
      {
        name: 'Max Temp',
        type: 'line',
        data: tmaxData,
        smooth: true,
        lineStyle: { color: '#ef4444', width: 3 },
        itemStyle: { color: '#ef4444' },
        symbolSize: 8
      },
      {
        name: 'Min Temp',
        type: 'line',
        data: tminData,
        smooth: true,
        lineStyle: { color: '#3b82f6', width: 3 },
        itemStyle: { color: '#3b82f6' },
        symbolSize: 8
      }
    ]
  }
  myChart.setOption(option, true)
}
</script>

<template>
  <div style="display: flex; height: 100vh; width: 100vw; background: #0f172a; color: white; overflow: hidden; font-family: sans-serif;">
    
    <div :style="{ width: isCollapsed ? '60px' : '260px', transition: 'width 0.3s', background: '#1e293b', flexShrink: 0, display: 'flex', flexDirection: 'column', borderRight: '1px solid rgba(255,255,255,0.05)' }">
      <div style="padding: 20px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid rgba(255,255,255,0.05);">
        <h2 v-if="!isCollapsed" style="font-size: 1.2rem; color: #f8fafc; margin: 0;">App Menu</h2>
        <button @click="isCollapsed = !isCollapsed" style="background:none; border:1px solid #38bdf8; color:#38bdf8; cursor:pointer; padding: 5px 10px; border-radius: 4px;">
          {{ isCollapsed ? '▶' : '◀' }}
        </button>
      </div>
      
      <div v-if="!isCollapsed" style="padding: 20px; display: flex; flex-direction: column; gap: 20px;">
        <div style="background: rgba(255,255,255,0.05); padding: 15px; border-radius: 8px; border: 1px dashed rgba(255,255,255,0.2);">
          <label style="display: block; margin-bottom: 10px; color: #94a3b8; font-size: 12px; font-weight: bold;">STEP 1: UPLOAD CSV</label>
          <input type="file" accept=".csv" @change="handleFileUpload" style="color: #cbd5e1; width: 100%; font-size: 12px;" />
        </div>

        <nav style="display: flex; flex-direction: column; gap: 8px;">
          <label style="color: #64748b; font-size: 12px; font-weight: bold; margin-bottom: 5px; text-transform: uppercase;">Views</label>
          <button @click="switchView('chart')" :style="{ padding: '12px', borderRadius: '8px', border: 'none', textAlign: 'left', cursor: 'pointer', background: activeView === 'chart' ? 'rgba(56, 189, 248, 0.15)' : 'transparent', color: activeView === 'chart' ? '#38bdf8' : '#cbd5e1' }">Trend Chart</button>
          <button @click="switchView('table')" :style="{ padding: '12px', borderRadius: '8px', border: 'none', textAlign: 'left', cursor: 'pointer', background: activeView === 'table' ? 'rgba(56, 189, 248, 0.15)' : 'transparent', color: activeView === 'table' ? '#38bdf8' : '#cbd5e1' }">Data Table</button>
        </nav>
      </div>
    </div>

    <div style="flex: 1; padding: 40px; display: flex; flex-direction: column; background: #0f172a;">
      <header style="margin-bottom: 20px; display: flex; justify-content: space-between; align-items: flex-end;">
        <div>
          <h1 style="color: #f8fafc; margin: 0; font-size: 1.8rem;">Weather Dashboard</h1>
          <p style="color: #64748b; margin-top: 5px;">Showing 7-day window from selected start date.</p>
        </div>

        <div v-if="isLoaded" style="display: flex; gap: 10px; background: #1e293b; padding: 10px 15px; border-radius: 10px; border: 1px solid #334155; align-items: center;">
          <label style="color: #94a3b8; font-size: 12px; font-weight: bold;">START DATE:</label>
          
          <select 
            v-model="selectedMonth" 
            @change="onMonthChange"
            style="background: #0f172a; color: #38bdf8; border: 1px solid #38bdf8; padding: 5px 8px; border-radius: 4px; outline: none; cursor: pointer; min-width: 65px;"
          >
            <option v-for="m in availableMonths" :key="m" :value="m">{{ monthNames[m - 1] }}</option>
          </select>

          <select 
            v-model="selectedDay" 
            @change="applyDateSelection"
            style="background: #0f172a; color: #38bdf8; border: 1px solid #38bdf8; padding: 5px 8px; border-radius: 4px; outline: none; cursor: pointer; min-width: 55px;"
          >
            <option v-for="d in availableDays" :key="d" :value="d">{{ d }}</option>
          </select>
        </div>
      </header>

      <div v-if="!isLoaded" style="flex: 1; display: flex; align-items: center; justify-content: center; background: rgba(30, 41, 59, 0.5); border-radius: 16px; border: 1px dashed rgba(255,255,255,0.1);">
        <p style="color:#64748b;">Please upload a CSV file to begin.</p>
      </div>

      <div v-else style="flex: 1; display: flex; flex-direction: column;">
        
        <div v-if="activeView === 'chart'" ref="chartRef" style="flex: 1; background: rgba(30, 41, 59, 0.7); border-radius: 16px; padding: 20px; box-shadow: 0 10px 30px rgba(0,0,0,0.3);"></div>

        <div v-else style="flex: 1; background: rgba(30, 41, 59, 0.7); border-radius: 16px; padding: 20px; overflow-y: auto;">
          <table style="width: 100%; border-collapse: collapse; text-align: left;">
            <thead>
              <tr style="border-bottom: 2px solid rgba(255,255,255,0.1); color: #94a3b8; font-size: 14px;">
                <th style="padding: 12px;">Date</th>
                <th style="padding: 12px; color: #ef4444;">Max Temp</th>
                <th style="padding: 12px; color: #3b82f6;">Min Temp</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in displayData" :key="index" style="border-bottom: 1px solid rgba(255,255,255,0.05);">
                <td style="padding: 12px; color: #f8fafc;">{{ row.displayDate }}</td>
                <td style="padding: 12px; color: #fca5a5;">{{ row.tmax.toFixed(2) }} °C</td>
                <td style="padding: 12px; color: #93c5fd;">{{ row.tmin.toFixed(2) }} °C</td>
              </tr>
            </tbody>
          </table>
        </div>

      </div>
    </div>
  </div>
</template>