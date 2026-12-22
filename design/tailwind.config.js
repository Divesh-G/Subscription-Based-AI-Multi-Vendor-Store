/** Tailwind tokens for SBMVS "Atelier" */
module.exports = {
  content: ['./index.html','./src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: { forest:'#20251F', moss:'#2E382F', ivory:'#F4F1E9', terra:'#AE563C', 'terra-lt':'#E59B80',
        sand:'#B6A58A', 'sand-lt':'#E6DFCE', line:'#D8D1C0', mute:'#656759', good:'#2d5a3d', warn:'#8a5a14', bad:'#a3342a' },
      fontFamily: { serif:['Instrument Serif','Georgia','serif'], sans:['Manrope','system-ui','sans-serif'], np:['Noto Sans Devanagari','sans-serif'] },
      borderRadius: { DEFAULT:'3px', none:'0' },
      boxShadow: { none:'none' },
    },
  },
};
