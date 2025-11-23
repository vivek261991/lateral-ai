import React, { useState, useEffect } from 'react';
import { StyleSheet, Text, View, TextInput, FlatList, TouchableOpacity, SafeAreaView, StatusBar } from 'react-native';

// REPLACE WITH YOUR PC'S LOCAL IP
const API_URL = 'http://192.168.1.X:8000';

export default function App() {
  const [text, setText] = useState('');
  const [thoughts, setThoughts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [summary, setSummary] = useState(null);

  useEffect(() => {
    fetchSummary();
  }, []);

  const fetchSummary = async () => {
    try {
      const res = await fetch(`${API_URL}/summary`);
      const data = await res.json();
      setSummary(data);
    } catch (e) {
      console.log("Error fetching summary", e);
    }
  };

  const handleSearch = async (query) => {
    setText(query);
    if (query.length < 2) {
      setThoughts([]);
      return;
    }

    try {
      const res = await fetch(`${API_URL}/search?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      setThoughts(data);
    } catch (e) {
      console.log("Search error", e);
    }
  };

  const handleSubmit = async () => {
    if (!text.trim()) return;

    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/thought`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text })
      });
      const data = await res.json();

      // Update list with new context
      setThoughts(data.related);
      setText('');
      fetchSummary(); // Refresh stats
    } catch (e) {
      alert("Error saving thought");
    } finally {
      setLoading(false);
    }
  };

  const renderItem = ({ item }) => (
    <View style={styles.item}>
      <View style={styles.row}>
        <Text style={styles.date}>{item.timestamp ? item.timestamp.substring(0, 10) : 'Unknown'}</Text>
        <Text style={styles.score}>{Math.round((1 - (item.score || 0)) * 100)}% Match</Text>
      </View>
      <Text style={styles.itemText}>{item.text}</Text>
    </View>
  );

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="light-content" />
      <View style={styles.header}>
        <Text style={styles.title}>Lateral Native</Text>
      </View>

      <View style={styles.inputContainer}>
        <TextInput
          style={styles.input}
          placeholder="Lateral thought..."
          placeholderTextColor="#666"
          value={text}
          onChangeText={handleSearch}
          onSubmitEditing={handleSubmit}
          returnKeyType="done"
        />
      </View>

      <FlatList
        data={thoughts}
        keyExtractor={item => item.id}
        renderItem={renderItem}
        style={styles.list}
        contentContainerStyle={styles.listContent}
      />

      {summary && !text && (
        <View style={styles.summaryContainer}>
            <Text style={styles.summaryTitle}>30 Day Snapshot</Text>
            <View style={styles.chips}>
                {Object.entries(summary).map(([cat, count]) => (
                    <View key={cat} style={styles.chip}>
                        <Text style={styles.chipText}>#{cat}: {count}</Text>
                    </View>
                ))}
            </View>
        </View>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#1A1A1A',
  },
  header: {
    padding: 20,
    alignItems: 'center',
  },
  title: {
    color: '#fff',
    fontSize: 20,
    fontWeight: 'bold',
  },
  inputContainer: {
    paddingHorizontal: 20,
    marginBottom: 10,
  },
  input: {
    backgroundColor: '#2D2D2D',
    color: '#fff',
    padding: 15,
    borderRadius: 12,
    fontSize: 16,
    borderWidth: 1,
    borderColor: '#333',
  },
  list: {
    flex: 1,
  },
  listContent: {
    paddingHorizontal: 20,
  },
  item: {
    backgroundColor: '#252525',
    padding: 15,
    borderRadius: 10,
    marginBottom: 10,
    borderLeftWidth: 3,
    borderLeftColor: '#555',
  },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 5,
  },
  date: {
    color: '#888',
    fontSize: 12,
  },
  score: {
    color: '#4CAF50',
    fontSize: 12,
    fontWeight: 'bold',
  },
  itemText: {
    color: '#eee',
    fontSize: 15,
  },
  summaryContainer: {
      padding: 20,
      borderTopWidth: 1,
      borderTopColor: '#333'
  },
  summaryTitle: {
      color: '#888',
      marginBottom: 10,
      fontSize: 12
  },
  chips: {
      flexDirection: 'row',
      flexWrap: 'wrap',
      gap: 10
  },
  chip: {
      backgroundColor: '#333',
      paddingVertical: 5,
      paddingHorizontal: 10,
      borderRadius: 15
  },
  chipText: {
      color: '#ccc',
      fontSize: 12
  }
});
