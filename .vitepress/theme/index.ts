import DefaultTheme from 'vitepress/theme'
import './custom.css'
import SeatRing from './components/SeatRing.vue'
import Table3v3 from './components/Table3v3.vue'
import ChainTransmission from './components/ChainTransmission.vue'

export default {
  extends: DefaultTheme,
  enhanceApp({ app }: { app: any }) {
    app.component('SeatRing', SeatRing)
    app.component('Table3v3', Table3v3)
    app.component('ChainTransmission', ChainTransmission)
  },
}
